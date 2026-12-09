"""Asyncio UDP/53 DNS transport listener with semaphore-bounded task scheduling."""

from __future__ import annotations

import asyncio
import logging

from nullroute.dnswire import MAX_UDP_PAYLOAD, Message, WireError, max_udp_size
from nullroute.transport.base import QueryHandler
from nullroute.transport.clientinfo import ClientInfo

logger = logging.getLogger(__name__)


def _client_max_udp(query_wire: bytes) -> int:
    try:
        msg = Message.unpack(query_wire)
        return max_udp_size(msg)
    except WireError:
        return MAX_UDP_PAYLOAD


def _fit_udp_payload(reply_wire: bytes, max_size: int) -> bytes:
    if len(reply_wire) <= max_size:
        return reply_wire
    try:
        msg = Message.unpack(reply_wire)
        return msg.truncate(max_size)
    except WireError:
        return reply_wire[:max_size]


class _UdpDnsProtocol(asyncio.DatagramProtocol):
    def __init__(
        self,
        handler: QueryHandler,
        max_inflight: int = 1024,
    ) -> None:
        self.handler = handler
        self.transport: asyncio.DatagramTransport | None = None
        self._sem = asyncio.Semaphore(max_inflight)
        self._tasks: set[asyncio.Task[None]] = set()

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        self.transport = transport  # type: ignore[assignment]

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        if self._sem.locked():
            logger.debug("UDP inflight limit reached; dropping packet from %s", addr[0])
            return
        task = asyncio.create_task(self._process(data, addr))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _process(self, data: bytes, addr: tuple[str, int]) -> None:
        async with self._sem:
            client = ClientInfo(ip=addr[0], transport="udp")
            try:
                reply = await self.handler.handle(data, client)
            except Exception:
                logger.exception("Unhandled error processing UDP query from %s", addr[0])
                return
            if reply is None or self.transport is None or self.transport.is_closing():
                return
            if len(reply) > MAX_UDP_PAYLOAD:
                limit = _client_max_udp(data)
                reply = _fit_udp_payload(reply, limit)
            self.transport.sendto(reply, addr)


class UdpDnsServer:
    """Manages an asyncio UDP DNS datagram listener."""

    def __init__(
        self,
        host: str,
        port: int,
        handler: QueryHandler,
        *,
        max_inflight: int = 1024,
    ) -> None:
        self.host = host
        self.port = port
        self.handler = handler
        self.max_inflight = max_inflight
        self._transport: asyncio.DatagramTransport | None = None
        self._protocol: _UdpDnsProtocol | None = None

    @property
    def bound_port(self) -> int:
        if self._transport is None:
            return self.port
        sock = self._transport.get_extra_info("sockname")
        return int(sock[1]) if sock else self.port

    async def start(self) -> None:
        loop = asyncio.get_running_loop()
        transport, protocol = await loop.create_datagram_endpoint(
            lambda: _UdpDnsProtocol(self.handler, max_inflight=self.max_inflight),
            local_addr=(self.host, self.port),
        )
        self._transport = transport
        self._protocol = protocol
        logger.info("UDP DNS listening on %s:%s", self.host, self.bound_port)

    async def stop(self) -> None:
        if self._transport is not None:
            self._transport.close()
            self._transport = None
        if self._protocol is not None and self._protocol._tasks:
            await asyncio.gather(*self._protocol._tasks, return_exceptions=True)
