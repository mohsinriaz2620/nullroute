"""Prometheus metrics and lightweight asyncio HTTP /metrics exposition server."""

from __future__ import annotations

import asyncio
import contextlib
import logging

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest

logger = logging.getLogger(__name__)

QUERIES_TOTAL = Counter(
    "nullroute_queries_total",
    "Total DNS queries handled by NullRoute",
    ["transport", "action"],
)
BLOCKED_TOTAL = Counter(
    "nullroute_blocked_total",
    "Total blocked DNS queries",
    ["reason"],
)
CACHE_HITS_TOTAL = Counter(
    "nullroute_cache_hits_total",
    "Total DNS cache hits",
    ["kind"],  # fresh | stale
)
QUERY_DURATION_SECONDS = Histogram(
    "nullroute_dns_query_duration_seconds",
    "End-to-end DNS pipeline latency in seconds",
    buckets=(0.0005, 0.001, 0.0025, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0),
)
FILTER_LOOKUP_DURATION_SECONDS = Histogram(
    "nullroute_filter_lookup_duration_seconds",
    "Filter engine lookup latency in seconds",
    buckets=(0.00001, 0.00005, 0.0001, 0.0005, 0.001, 0.005, 0.01),
)
UPSTREAM_RTT_SECONDS = Histogram(
    "nullroute_upstream_rtt_seconds",
    "Upstream DNS query RTT in seconds",
    ["upstream"],
    buckets=(0.002, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5),
)
BLOCKLIST_DOMAINS = Gauge(
    "nullroute_blocklist_domains",
    "Number of active rules loaded in the filter snapshot",
)


class MetricsServer:
    """Lightweight asyncio HTTP server exposing /metrics for Prometheus."""

    def __init__(self, host: str = "127.0.0.1", port: int = 9090) -> None:
        self.host = host
        self.port = port
        self._server: asyncio.Server | None = None

    @property
    def bound_port(self) -> int:
        if self._server is None or not self._server.sockets:
            return self.port
        return int(self._server.sockets[0].getsockname()[1])

    async def start(self) -> None:
        self._server = await asyncio.start_server(self._handle, self.host, self.port)
        logger.info("Prometheus metrics listening on http://%s:%s/metrics", self.host, self.bound_port)

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            request_line = await asyncio.wait_for(reader.readline(), timeout=2.0)
            # Drain remaining headers quickly
            while True:
                line = await asyncio.wait_for(reader.readline(), timeout=2.0)
                if line in (b"\r\n", b"\n", b""):
                    break
            parts = request_line.decode("ascii", errors="ignore").split()
            path = parts[1] if len(parts) >= 2 else "/"
            if path.startswith("/metrics"):
                body = generate_latest()
                header = (
                    f"HTTP/1.1 200 OK\r\n"
                    f"Content-Type: {CONTENT_TYPE_LATEST}\r\n"
                    f"Content-Length: {len(body)}\r\n"
                    f"Connection: close\r\n\r\n"
                ).encode("ascii")
                writer.write(header + body)
            else:
                body = b"Not Found\n"
                header = (
                    f"HTTP/1.1 404 Not Found\r\n"
                    f"Content-Length: {len(body)}\r\n"
                    f"Connection: close\r\n\r\n"
                ).encode("ascii")
                writer.write(header + body)
            await writer.drain()
        except Exception:
            pass
        finally:
            writer.close()
            with contextlib.suppress(Exception):
                await writer.wait_closed()

    async def stop(self) -> None:
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None
