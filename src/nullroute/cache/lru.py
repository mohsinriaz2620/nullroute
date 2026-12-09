"""Single-threaded OrderedDict LRU DNS response cache."""

from __future__ import annotations

import time
from collections import OrderedDict

from nullroute.cache.entry import CacheEntry

type CacheKey = tuple[str, int, int]


class DnsCache:
    """Bounded LRU DNS response cache keyed by (lower-case qname, qtype, qclass)."""

    def __init__(self, max_entries: int = 100_000, *, optimistic: bool = True) -> None:
        self.max_entries = max(1, max_entries)
        self.optimistic = optimistic
        self._store: OrderedDict[CacheKey, CacheEntry] = OrderedDict()
        self.hits = 0
        self.stale_hits = 0
        self.misses = 0

    @staticmethod
    def make_key(qname: str, qtype: int, qclass: int) -> CacheKey:
        return (qname.rstrip(".").lower() or ".", qtype, qclass)

    def get(
        self,
        key: CacheKey,
        *,
        now: float | None = None,
    ) -> tuple[CacheEntry | None, bool]:
        """Look up key. Returns (entry, is_stale).

        If expired and optimistic is disabled, evicts and returns (None, False).
        """
        entry = self._store.get(key)
        if entry is None:
            self.misses += 1
            return None, False

        current = now if now is not None else time.monotonic()
        if entry.is_expired(current):
            if not self.optimistic:
                del self._store[key]
                self.misses += 1
                return None, False
            self._store.move_to_end(key)
            self.stale_hits += 1
            return entry, True

        self._store.move_to_end(key)
        self.hits += 1
        return entry, False

    def put(
        self,
        key: CacheKey,
        wire: bytes,
        ttl: int,
        *,
        negative: bool = False,
        now: float | None = None,
    ) -> None:
        if ttl <= 0:
            return
        current = now if now is not None else time.monotonic()
        if key in self._store:
            self._store.move_to_end(key)
        elif len(self._store) >= self.max_entries:
            self._store.popitem(last=False)
        self._store[key] = CacheEntry(
            wire=wire,
            inserted_at=current,
            ttl=ttl,
            negative=negative,
        )

    def delete(self, key: CacheKey) -> None:
        self._store.pop(key, None)

    def clear(self) -> None:
        self._store.clear()

    def __len__(self) -> int:
        return len(self._store)
