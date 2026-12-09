"""Asyncio TCP/53 DNS listener with RFC 7766 2-byte length framing."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import ssl
import struct

from nullroute.transport.base import QueryHandler
from nullroute.transport.clientinfo import ClientInfo

logger = logging.getLogger(__name__)

_LEN_STRUCT = struct.Struct("!H")


async def handle_framed_stream(
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
    handler: QueryHandler,
    *,
    transport_name: str,
    idle_timeout: float,
    max_message_size: int,
    conn_sem: asyncio.Semaphore,
) -> None:
    """Shared pipelined 2-byte length-prefixed DNS stream loop for TCP and DoT."""
    peer = writer.get_extra_info("peername")
    client_ip = str(peer[0]) if peer else "0.0.0.0"

    if conn_sem.locked():
        writer.close()
        return

    async with conn_sem:
        try:
            while True:
                try:
                    len_bytes = await asyncio.wait_for(reader.readexactly(2), timeout=idle_timeout)
                except (TimeoutError, asyncio.IncompleteReadError):
                    break

                (msg_len,) = _LEN_STRUCT.unpack(len_bytes)
                if msg_len == 0 or msg_len > max_message_size:
                    break

                try:
                    wire = await asyncio.wait_for(
                        reader.readexactly(msg_len), timeout=idle_timeout
                    )
                except (TimeoutError, asyncio.IncompleteReadError):
                    break

                client = ClientInfo(ip=client_ip, transport=transport_name)
                reply = await handler.handle(wire, client)
                if reply is None:
                    continue
                if len(reply) > 65535:
                    continue

                writer.write(_LEN_STRUCT.pack(len(reply)) + reply)
                await writer.drain()
        except (ConnectionResetError, BrokenPipeError, OSError):
            pass
        except Exception:
            logger.exception("Unhandled error in %s stream from %s", transport_name, client_ip)
        finally:
            writer.close()
            with contextlib.suppress(Exception):
                await writer.wait_closed()


class TcpDnsServer:
    """Asyncio TCP/53 DNS server."""

    def __init__(
        self,
        host: str,
        port: int,
        handler: QueryHandler,
        *,
        idle_timeout: float = 10.0,
        max_connections: int = 512,
        max_message_size: int = 65535,
        ssl_context: ssl.SSLContext | None = None,
        transport_name: str = "tcp",
    ) -> None:
        self.host = host
        self.port = port
        self.handler = handler
        self.idle_timeout = idle_timeout
        self.max_message_size = max_message_size
        self.ssl_context = ssl_context
        self.transport_name = transport_name
        self._sem = asyncio.Semaphore(max_connections)
        self._server: asyncio.Server | None = None

    @property
    def bound_port(self) -> int:
        if self._server is None or not self._server.sockets:
            return self.port
        return int(self._server.sockets[0].getsockname()[1])

    async def start(self) -> None:
        self._server = await asyncio.start_server(
            self._on_connect,
            host=self.host,
            port=self.port,
            ssl=self.ssl_context,
        )
        logger.info("%s DNS listening on %s:%s", self.transport_name.upper(), self.host, self.bound_port)

    async def _on_connect(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        await handle_framed_stream(
            reader,
            writer,
            self.handler,
            transport_name=self.transport_name,
            idle_timeout=self.idle_timeout,
            max_message_size=self.max_message_size,
            conn_sem=self._sem,
        )

    async def stop(self) -> None:
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None
