"""Cache entry representation with elapsed TTL decrement and wire ID rewriting."""

from __future__ import annotations

import time
from dataclasses import dataclass

from nullroute.dnswire import Message, decrement_ttls, rewrite_wire_id, set_all_ttls


@dataclass(slots=True)
class CacheEntry:
    """Cached DNS wire reply with insertion timestamp and minimum TTL."""

    wire: bytes
    inserted_at: float
    ttl: int
    negative: bool = False

    def elapsed(self, now: float | None = None) -> float:
        current = now if now is not None else time.monotonic()
        return max(0.0, current - self.inserted_at)

    def is_expired(self, now: float | None = None) -> bool:
        return self.elapsed(now) >= self.ttl

    def remaining_ttl(self, now: float | None = None) -> int:
        rem = int(self.ttl - self.elapsed(now))
        return max(0, rem)

    def materialize(
        self,
        query_id: int,
        *,
        now: float | None = None,
        optimistic_ttl: int | None = None,
    ) -> bytes:
        """Return wire bytes with query_id rewritten and TTLs adjusted for elapsed time."""
        elapsed = self.elapsed(now)
        if optimistic_ttl is not None:
            msg = Message.unpack(self.wire)
            msg.header.id = query_id & 0xFFFF
            set_all_ttls(msg, optimistic_ttl)
            return msg.pack(compress=True)

        if elapsed < 1.0:
            return rewrite_wire_id(self.wire, query_id)

        msg = Message.unpack(self.wire)
        msg.header.id = query_id & 0xFFFF
        decrement_ttls(msg, elapsed, floor=1)
        return msg.pack(compress=True)
