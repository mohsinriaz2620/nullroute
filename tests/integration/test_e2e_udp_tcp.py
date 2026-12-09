"""End-to-end integration tests for UDP and TCP DNS listeners."""

import asyncio
import struct

from nullroute.cache import DnsCache
from nullroute.dnswire import ARecord, Header, Message, Question, ResourceRecord, RRClass, RRType
from nullroute.filtering import FilterEngine, build_snapshot
from nullroute.pipeline import DnsPipeline
from nullroute.transport import TcpDnsServer, UdpDnsServer
from nullroute.upstream import PlainUpstreamClient, UpstreamForwarder


class _DummyUpstreamServer:
    """In-process UDP DNS responder pretending to be an upstream resolver."""

    def __init__(self) -> None:
        self.transport: asyncio.DatagramTransport | None = None
        self.port = 0

    async def start(self) -> None:
        loop = asyncio.get_running_loop()

        class _Proto(asyncio.DatagramProtocol):
            def connection_made(self, transport: asyncio.BaseTransport) -> None:
                self.transport = transport  # type: ignore[assignment]

            def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
                q = Message.unpack(data)
                qname = q.questions[0].qname
                reply = Message.make_response(
                    q,
                    answers=[
                        ResourceRecord(qname, RRType.A, RRClass.IN, 60, ARecord("93.184.216.34"))
                    ],
                )
                self.transport.sendto(reply.pack(), addr)

        transport, _ = await loop.create_datagram_endpoint(_Proto, local_addr=("127.0.0.1", 0))
        self.transport = transport
        self.port = int(transport.get_extra_info("sockname")[1])

    async def stop(self) -> None:
        if self.transport:
            self.transport.close()


async def test_e2e_udp_and_tcp_listeners() -> None:
    up = _DummyUpstreamServer()
    await up.start()

    engine = FilterEngine(build_snapshot(deny_suffix={"blocked.test"}))
    pipeline = DnsPipeline(
        filter_engine=engine,
        cache=DnsCache(),
        forwarder=UpstreamForwarder([PlainUpstreamClient("127.0.0.1", up.port)]),
    )

    udp_srv = UdpDnsServer("127.0.0.1", 0, pipeline)
    tcp_srv = TcpDnsServer("127.0.0.1", 0, pipeline)
    await udp_srv.start()
    await tcp_srv.start()

    try:
        # UDP query for allowed domain
        client = PlainUpstreamClient("127.0.0.1", udp_srv.bound_port)
        q_ok = Message(header=Header.build(id=101, rd=1, qdcount=1), questions=[Question("example.com", RRType.A)]).pack()
        resp_ok = Message.unpack(await client.exchange(q_ok, timeout=2.0))
        assert resp_ok.answers[0].rdata == ARecord("93.184.216.34")

        # TCP query for blocked domain
        reader, writer = await asyncio.open_connection("127.0.0.1", tcp_srv.bound_port)
        q_blk = Message(header=Header.build(id=202, rd=1, qdcount=1), questions=[Question("sub.blocked.test", RRType.A)]).pack()
        writer.write(struct.pack("!H", len(q_blk)) + q_blk)
        await writer.drain()
        (rlen,) = struct.unpack("!H", await reader.readexactly(2))
        resp_blk = Message.unpack(await reader.readexactly(rlen))
        assert resp_blk.answers[0].rdata == ARecord("0.0.0.0")
        writer.close()
        await writer.wait_closed()
    finally:
        await tcp_srv.stop()
        await udp_srv.stop()
        await up.stop()
