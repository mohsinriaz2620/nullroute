"""DNS-over-TLS (DoT) upstream client with reusable connection pooling."""

from __future__ import annotations

import asyncio
import contextlib
import ssl
import struct


class DoTUpstreamClient:
    """Async DoT upstream client (RFC 7858) with pooled TLS connections."""

    def __init__(
        self,
        host: str,
        port: int = 853,
        *,
        server_hostname: str | None = None,
        ssl_context: ssl.SSLContext | None = None,
        pool_size: int = 4,
    ) -> None:
        self.host = host
        self.port = port
        self.server_hostname = server_hostname or host
        self.uri = f"tls://{host}:{port}"
        self._pool: asyncio.Queue[tuple[asyncio.StreamReader, asyncio.StreamWriter]] = asyncio.Queue(
            maxsize=pool_size
        )
        if ssl_context is not None:
            self._ssl_ctx = ssl_context
        else:
            ctx = ssl.create_default_context()
            ctx.minimum_version = ssl.TLSVersion.TLSv1_2
            self._ssl_ctx = ctx

    async def _acquire(self, timeout: float) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        while not self._pool.empty():
            reader, writer = self._pool.get_nowait()
            if not writer.is_closing():
                return reader, writer
        async with asyncio.timeout(timeout):
            return await asyncio.open_connection(
                self.host,
                self.port,
                ssl=self._ssl_ctx,
                server_hostname=self.server_hostname,
            )

    def _release(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        if writer.is_closing() or self._pool.full():
            writer.close()
            return
        self._pool.put_nowait((reader, writer))

    async def _send_once(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        wire: bytes,
        timeout: float,
    ) -> bytes:
        async with asyncio.timeout(timeout):
            writer.write(struct.pack("!H", len(wire)) + wire)
            await writer.drain()
            len_hdr = await reader.readexactly(2)
            (resp_len,) = struct.unpack("!H", len_hdr)
            return await reader.readexactly(resp_len)

    async def exchange(self, wire: bytes, timeout: float) -> bytes:
        # Try pooled connection first; if stale/EOF, open a fresh TLS connection once.
        for attempt in range(2):
            reader, writer = await self._acquire(timeout)
            try:
                reply = await self._send_once(reader, writer, wire, timeout)
                self._release(reader, writer)
                return reply
            except (EOFError, ConnectionResetError, BrokenPipeError, OSError):
                writer.close()
                if attempt == 1:
                    raise
            except Exception:
                writer.close()
                raise
        raise RuntimeError("Unreachable DoT exchange state")

    async def close(self) -> None:
        while not self._pool.empty():
            _, writer = self._pool.get_nowait()
            writer.close()
            with contextlib.suppress(Exception):
                await writer.wait_closed()
