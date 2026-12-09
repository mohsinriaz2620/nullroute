"""Plain UDP/TCP upstream DNS client with automatic TCP fallback on TC=1."""

from __future__ import annotations

import asyncio
import contextlib
import struct
from typing import Protocol


class UpstreamClient(Protocol):
    uri: str

    async def exchange(self, wire: bytes, timeout: float) -> bytes: ...
    async def close(self) -> None: ...


class _UdpClientProtocol(asyncio.DatagramProtocol):
    def __init__(self, future: asyncio.Future[bytes]) -> None:
        self._future = future
        self.transport: asyncio.DatagramTransport | None = None

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        self.transport = transport  # type: ignore[assignment]

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        if not self._future.done():
            self._future.set_result(data)

    def error_received(self, exc: Exception) -> None:
        if not self._future.done():
            self._future.set_exception(exc)

    def connection_lost(self, exc: Exception | None) -> None:
        if exc is not None and not self._future.done():
            self._future.set_exception(exc)


async def exchange_tcp_framed(host: str, port: int, wire: bytes, timeout: float) -> bytes:
    """Send a single length-prefixed DNS query over TCP and read the reply."""
    async with asyncio.timeout(timeout):
        reader, writer = await asyncio.open_connection(host, port)
        try:
            writer.write(struct.pack("!H", len(wire)) + wire)
            await writer.drain()
            len_hdr = await reader.readexactly(2)
            (resp_len,) = struct.unpack("!H", len_hdr)
            return await reader.readexactly(resp_len)
        finally:
            writer.close()
            with contextlib.suppress(Exception):
                await writer.wait_closed()


class PlainUpstreamClient:
    """Plain UDP upstream client that retries over TCP when TC=1."""

    def __init__(self, host: str, port: int = 53, *, tcp_only: bool = False) -> None:
        self.host = host
        self.port = port
        self.tcp_only = tcp_only
        scheme = "tcp" if tcp_only else "udp"
        self.uri = f"{scheme}://{host}:{port}"

    async def exchange(self, wire: bytes, timeout: float) -> bytes:
        if self.tcp_only:
            return await exchange_tcp_framed(self.host, self.port, wire, timeout)

        loop = asyncio.get_running_loop()
        fut: asyncio.Future[bytes] = loop.create_future()
        transport, _ = await loop.create_datagram_endpoint(
            lambda: _UdpClientProtocol(fut),
            remote_addr=(self.host, self.port),
        )
        try:
            transport.sendto(wire)
            async with asyncio.timeout(timeout):
                reply = await fut
        finally:
            transport.close()

        # Check TC bit (byte 2 bit 1: 0x02) -> retry over TCP per RFC 7766
        if len(reply) >= 4 and (reply[2] & 0x02):
            return await exchange_tcp_framed(self.host, self.port, wire, timeout)
        return reply

    async def close(self) -> None:
        return None
