"""End-to-end integration tests for DoT (TLS) and DoH (RFC 8484 HTTP/2 ASGI)."""

import datetime
import ipaddress
import ssl
from pathlib import Path

import httpx
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from nullroute.cache import DnsCache
from nullroute.dnswire import (
    ARecord,
    Header,
    Message,
    Question,
    Rcode,
    ResourceRecord,
    RRClass,
    RRType,
)
from nullroute.filtering import FilterEngine, build_snapshot
from nullroute.pipeline import DnsPipeline
from nullroute.pipeline.resolver import PipelineSettings
from nullroute.sinkhole import BlockingMode
from nullroute.transport import DoTDnsServer, ReloadableTLSContext, create_doh_app
from nullroute.upstream import DoTUpstreamClient, UpstreamForwarder


def _generate_self_signed(cert_path: Path, key_path: Path) -> None:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    now = datetime.datetime.now(datetime.UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=5))
        .not_valid_after(now + datetime.timedelta(days=1))
        .add_extension(
            x509.SubjectAlternativeName(
                [x509.DNSName("localhost"), x509.IPAddress(ipaddress.IPv4Address("127.0.0.1"))]
            ),
            critical=False,
        )
        .sign(key, hashes.SHA256())
    )
    key_path.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.TraditionalOpenSSL,
            serialization.NoEncryption(),
        )
    )
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))


class _NxUpstream:
    uri = "udp://127.0.0.1:5335"

    async def exchange(self, wire: bytes, timeout: float) -> bytes:
        q = Message.unpack(wire)
        if q.questions[0].qname == "nonexistent.test":
            return Message.make_response(q, rcode=Rcode.NXDOMAIN).pack()
        return Message.make_response(
            q,
            answers=[ResourceRecord(q.questions[0].qname, RRType.A, RRClass.IN, 120, ARecord("93.184.216.34"))],
        ).pack()

    async def close(self) -> None:
        return None


async def test_e2e_dot_and_doh(tmp_path: Path) -> None:
    cert_path = tmp_path / "server.crt"
    key_path = tmp_path / "server.key"
    _generate_self_signed(cert_path, key_path)

    engine = FilterEngine(build_snapshot(deny_suffix={"ads.test"}))
    pipeline = DnsPipeline(
        filter_engine=engine,
        cache=DnsCache(),
        forwarder=UpstreamForwarder([_NxUpstream()]),
        settings=PipelineSettings(blocking_mode=BlockingMode.NULL),
    )

    # 1. DoT server + DoT client
    tls_mgr = ReloadableTLSContext(cert_path, key_path)
    dot_srv = DoTDnsServer("127.0.0.1", 0, pipeline, tls_mgr.get_context())
    await dot_srv.start()

    client_ssl = ssl.create_default_context(cafile=str(cert_path))
    dot_client = DoTUpstreamClient("127.0.0.1", dot_srv.bound_port, server_hostname="localhost", ssl_context=client_ssl)

    try:
        q = Message(header=Header.build(id=77, rd=1, qdcount=1), questions=[Question("example.com", RRType.A)]).pack()
        reply = Message.unpack(await dot_client.exchange(q, timeout=2.0))
        assert reply.answers[0].rdata == ARecord("93.184.216.34")
    finally:
        await dot_client.close()
        await dot_srv.stop()

    # 2. DoH ASGI RFC 8484 test (POST + HTTP 200 on NXDOMAIN + 415 on bad content-type)
    doh_app = create_doh_app(pipeline)
    transport = httpx.ASGITransport(app=doh_app)
    async with httpx.AsyncClient(transport=transport, base_url="https://localhost") as client:
        q_nx = Message(header=Header.build(id=88, rd=1, qdcount=1), questions=[Question("nonexistent.test", RRType.A)]).pack()
        resp = await client.post(
            "/dns-query",
            content=q_nx,
            headers={"Content-Type": "application/dns-message"},
        )
        assert resp.status_code == 200
        assert resp.headers["content-type"] == "application/dns-message"
        assert Message.unpack(resp.content).header.rcode == Rcode.NXDOMAIN

        bad_ct = await client.post("/dns-query", content=q_nx, headers={"Content-Type": "text/plain"})
        assert bad_ct.status_code == 415
