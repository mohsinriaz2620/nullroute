"""Upstream DNS forwarder supporting failover and race strategies."""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from enum import StrEnum
from urllib.parse import urlparse

from nullroute.upstream.doh_client import DoHUpstreamClient
from nullroute.upstream.dot_client import DoTUpstreamClient
from nullroute.upstream.health import UpstreamHealth
from nullroute.upstream.plain import PlainUpstreamClient, UpstreamClient


class ForwardStrategy(StrEnum):
    FAILOVER = "failover"
    RACE = "race"


@dataclass(slots=True)
class UpstreamResponse:
    wire: bytes
    upstream_uri: str
    rtt_ms: float


class AllUpstreamsFailedError(RuntimeError):
    """Raised when every configured upstream fails or times out."""


def build_upstream_client(uri: str) -> UpstreamClient:
    """Parse an upstream URI (udp://, tcp://, tls://, https://) into a client."""
    parsed = urlparse(uri)
    scheme = parsed.scheme.lower()
    if scheme == "udp":
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 53
        return PlainUpstreamClient(host, port, tcp_only=False)
    if scheme == "tcp":
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 53
        return PlainUpstreamClient(host, port, tcp_only=True)
    if scheme == "tls":
        host = parsed.hostname or "1.1.1.1"
        port = parsed.port or 853
        return DoTUpstreamClient(host, port)
    if scheme == "https":
        return DoHUpstreamClient(uri)
    raise ValueError(f"Unsupported upstream scheme: {uri}")


class UpstreamForwarder:
    """Forwards DNS wire queries to configured upstreams via failover or race."""

    def __init__(
        self,
        clients: list[UpstreamClient],
        *,
        strategy: ForwardStrategy | str = ForwardStrategy.FAILOVER,
        timeout_seconds: float = 2.5,
    ) -> None:
        self.clients = clients
        self.strategy = ForwardStrategy(strategy)
        self.timeout_seconds = timeout_seconds
        self.health: dict[str, UpstreamHealth] = {
            c.uri: UpstreamHealth(uri=c.uri) for c in clients
        }

    @classmethod
    def from_uris(
        cls,
        uris: list[str],
        *,
        strategy: ForwardStrategy | str = ForwardStrategy.FAILOVER,
        timeout_ms: int = 2500,
    ) -> UpstreamForwarder:
        clients = [build_upstream_client(u) for u in uris]
        return cls(
            clients,
            strategy=strategy,
            timeout_seconds=max(0.1, timeout_ms / 1000.0),
        )

    def _ordered_clients(self) -> list[UpstreamClient]:
        now = time.monotonic()
        healthy = [c for c in self.clients if self.health[c.uri].is_healthy(now)]
        unhealthy = [c for c in self.clients if not self.health[c.uri].is_healthy(now)]
        return healthy + unhealthy

    async def _query_one(self, client: UpstreamClient, wire: bytes) -> UpstreamResponse:
        start = time.perf_counter()
        try:
            reply = await client.exchange(wire, self.timeout_seconds)
        except Exception:
            self.health[client.uri].record_failure()
            raise
        rtt_ms = (time.perf_counter() - start) * 1000.0
        self.health[client.uri].record_success(rtt_ms)
        return UpstreamResponse(wire=reply, upstream_uri=client.uri, rtt_ms=rtt_ms)

    async def forward(self, wire: bytes) -> UpstreamResponse:
        if not self.clients:
            raise AllUpstreamsFailedError("No upstream servers configured")

        if self.strategy == ForwardStrategy.RACE:
            return await self._forward_race(wire)
        return await self._forward_failover(wire)

    async def _forward_failover(self, wire: bytes) -> UpstreamResponse:
        last_exc: Exception | None = None
        for client in self._ordered_clients():
            try:
                return await self._query_one(client, wire)
            except Exception as exc:
                last_exc = exc
                continue
        raise AllUpstreamsFailedError(f"All upstreams failed: {last_exc}") from last_exc

    async def _forward_race(self, wire: bytes) -> UpstreamResponse:
        clients = self._ordered_clients()
        tasks = [asyncio.create_task(self._query_one(c, wire)) for c in clients]
        pending: set[asyncio.Task[UpstreamResponse]] = set(tasks)
        last_exc: BaseException | None = None

        try:
            while pending:
                done, pending = await asyncio.wait(
                    pending, return_when=asyncio.FIRST_COMPLETED
                )
                for task in done:
                    exc = task.exception()
                    if exc is None:
                        result = task.result()
                        for p in pending:
                            p.cancel()
                        if pending:
                            await asyncio.gather(*pending, return_exceptions=True)
                        return result
                    last_exc = exc
        finally:
            for p in pending:
                p.cancel()

        raise AllUpstreamsFailedError(f"All raced upstreams failed: {last_exc}")

    async def close(self) -> None:
        await asyncio.gather(*(c.close() for c in self.clients), return_exceptions=True)
