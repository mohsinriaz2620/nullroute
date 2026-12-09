"""Single-flight background refresh coordinator for optimistic stale cache hits."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

from nullroute.cache.lru import CacheKey

logger = logging.getLogger(__name__)


class OptimisticRefresher:
    """Deduplicates background refreshes per cache key using in-flight asyncio Tasks."""

    def __init__(self) -> None:
        self._inflight: dict[CacheKey, asyncio.Task[None]] = {}

    @property
    def inflight_count(self) -> int:
        return len(self._inflight)

    def trigger(self, key: CacheKey, coro_factory: Callable[[], Awaitable[None]]) -> bool:
        """Start a background refresh for key if one is not already running."""
        if key in self._inflight:
            return False

        async def _runner() -> None:
            try:
                await coro_factory()
            except Exception as exc:
                logger.debug("Optimistic refresh failed for %s: %s", key, exc)
            finally:
                self._inflight.pop(key, None)

        task = asyncio.create_task(_runner())
        self._inflight[key] = task
        return True

    async def shutdown(self) -> None:
        tasks = list(self._inflight.values())
        for t in tasks:
            t.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        self._inflight.clear()
