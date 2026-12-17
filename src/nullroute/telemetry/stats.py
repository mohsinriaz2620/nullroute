"""In-memory dashboard statistics, 24h minute buckets, and SSE subscriber broadcast."""

from __future__ import annotations

import asyncio
import contextlib
import time
from collections import Counter, deque
from dataclasses import dataclass
from typing import Any

from nullroute.telemetry.ringbuffer import QueryEvent


@dataclass(slots=True)
class MinuteBucket:
    minute_ts: int
    total: int = 0
    allowed: int = 0
    blocked: int = 0
    cached: int = 0
    error: int = 0


class LiveStats:
    """Maintains real-time counters, 1-minute buckets (24h), top lists, and SSE subscribers."""

    def __init__(self) -> None:
        self.total_queries: int = 0
        self.blocked_queries: int = 0
        self.cached_queries: int = 0
        self.allowed_queries: int = 0
        self.error_queries: int = 0
        self.total_latency_ms: float = 0.0

        self._buckets: deque[MinuteBucket] = deque(maxlen=1440)
        self._top_blocked: Counter[str] = Counter()
        self._top_domains: Counter[str] = Counter()
        self._top_clients: Counter[str] = Counter()
        self._recent: deque[dict[str, Any]] = deque(maxlen=50)
        self._subscribers: set[asyncio.Queue[dict[str, Any]]] = set()

    def record(
        self,
        event: QueryEvent,
        *,
        include_details: bool = True,
        client_name: str | None = None,
    ) -> None:
        self.total_queries += 1
        self.total_latency_ms += event.latency_ms

        minute_ts = int(event.ts // 60) * 60
        if not self._buckets or self._buckets[-1].minute_ts != minute_ts:
            self._buckets.append(MinuteBucket(minute_ts=minute_ts))
        bucket = self._buckets[-1]
        bucket.total += 1

        if event.action in ("BLOCKED", "BLOCKED_CNAME"):
            self.blocked_queries += 1
            bucket.blocked += 1
            if include_details:
                self._top_blocked[event.qname] += 1
        elif event.action in ("CACHED", "STALE"):
            self.cached_queries += 1
            bucket.cached += 1
        elif event.action == "ALLOWED":
            self.allowed_queries += 1
            bucket.allowed += 1
        else:
            self.error_queries += 1
            bucket.error += 1

        if include_details:
            self._top_domains[event.qname] += 1
            if event.client_ip:
                self._top_clients[event.client_ip] += 1

        payload = {
            "ts": event.ts,
            "client_ip": event.client_ip,
            "client_name": client_name,
            "transport": event.transport,
            "qname": event.qname if include_details else "<redacted>",
            "qtype": event.qtype,
            "action": event.action,
            "rcode": event.rcode,
            "reason": event.reason,
            "matched_rule": event.matched_rule,
            "cname_chain": event.cname_chain,
            "latency_ms": round(event.latency_ms, 2),
        }
        self._recent.appendleft(payload)
        for q in list(self._subscribers):
            if q.full():
                with contextlib.suppress(asyncio.QueueEmpty):
                    q.get_nowait()
            q.put_nowait(payload)

    def summary(self, blocklist_size: int = 0) -> dict[str, Any]:
        total = self.total_queries
        blocked_pct = round((self.blocked_queries / total) * 100.0, 2) if total else 0.0
        cache_hit_pct = round((self.cached_queries / total) * 100.0, 2) if total else 0.0
        avg_latency = round(self.total_latency_ms / total, 2) if total else 0.0
        return {
            "total_queries": total,
            "blocked_queries": self.blocked_queries,
            "cached_queries": self.cached_queries,
            "allowed_queries": self.allowed_queries,
            "error_queries": self.error_queries,
            "blocked_pct": blocked_pct,
            "cache_hit_pct": cache_hit_pct,
            "avg_latency_ms": avg_latency,
            "blocklist_size": blocklist_size,
        }

    def timeseries(self, hours: int = 24) -> list[dict[str, Any]]:
        cutoff = int(time.time()) - hours * 3600
        return [
            {
                "ts": b.minute_ts,
                "total": b.total,
                "allowed": b.allowed,
                "blocked": b.blocked,
                "cached": b.cached,
                "error": b.error,
            }
            for b in self._buckets
            if b.minute_ts >= cutoff
        ]

    def top(self, kind: str, limit: int = 10) -> list[dict[str, Any]]:
        if kind == "blocked":
            src = self._top_blocked
        elif kind == "clients":
            src = self._top_clients
        else:
            src = self._top_domains
        return [{"name": k, "count": v} for k, v in src.most_common(limit)]

    def recent_events(self) -> list[dict[str, Any]]:
        return list(self._recent)

    def subscribe(self) -> asyncio.Queue[dict[str, Any]]:
        q: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=256)
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue[dict[str, Any]]) -> None:
        self._subscribers.discard(q)
