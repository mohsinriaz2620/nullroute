"""End-to-end integration test for CNAME uncloaking over UDP."""

import json
from pathlib import Path

from nullroute.cache import DnsCache
from nullroute.dnswire import (
    ARecord,
    Header,
    Message,
    NameRecord,
    Question,
    ResourceRecord,
    RRClass,
    RRType,
)
from nullroute.filtering import FilterEngine, build_snapshot
from nullroute.pipeline import DnsPipeline
from nullroute.transport import UdpDnsServer
from nullroute.upstream import PlainUpstreamClient, UpstreamForwarder


class _CloakedUpstream:
    def __init__(self, chain: list[str], final_ip: str) -> None:
        self.uri = "udp://127.0.0.1:5335"
        self.chain = chain
        self.final_ip = final_ip

    async def exchange(self, wire: bytes, timeout: float) -> bytes:
        q = Message.unpack(wire)
        answers = []
        for idx in range(len(self.chain) - 1):
            answers.append(
                ResourceRecord(self.chain[idx], RRType.CNAME, RRClass.IN, 120, NameRecord(self.chain[idx + 1]))
            )
        answers.append(ResourceRecord(self.chain[-1], RRType.A, RRClass.IN, 60, ARecord(self.final_ip)))
        return Message.make_response(q, answers=answers).pack()

    async def close(self) -> None:
        return None


async def test_e2e_cname_uncloaking_over_udp(fixtures_dir: Path) -> None:
    fx = json.loads((fixtures_dir / "cname_cloaked.json").read_text())
    engine = FilterEngine(build_snapshot(deny_suffix={fx["blocked_target"]}))
    pipeline = DnsPipeline(
        filter_engine=engine,
        cache=DnsCache(),
        forwarder=UpstreamForwarder([_CloakedUpstream(fx["cname_chain"], fx["final_ip"])]),
    )
    udp_srv = UdpDnsServer("127.0.0.1", 0, pipeline)
    await udp_srv.start()
    try:
        client = PlainUpstreamClient("127.0.0.1", udp_srv.bound_port)
        q = Message(
            header=Header.build(id=999, rd=1, qdcount=1),
            questions=[Question(fx["query"]["qname"], RRType.A)],
        ).pack()
        resp = Message.unpack(await client.exchange(q, timeout=2.0))
        assert len(resp.answers) == 1
        assert resp.answers[0].rdata == ARecord("0.0.0.0")
    finally:
        await udp_srv.stop()
