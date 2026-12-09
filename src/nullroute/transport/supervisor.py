"""Transport supervisor starting and gracefully stopping all DNS listeners."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from typing import Protocol

logger = logging.getLogger(__name__)


class ManagedListener(Protocol):
    async def start(self) -> None: ...
    async def stop(self) -> None: ...


class TransportSupervisor:
    """Starts all DNS listeners with retry backoff and tears them down cleanly on shutdown."""

    def __init__(
        self,
        listeners: list[ManagedListener],
        *,
        max_start_retries: int = 3,
        initial_backoff: float = 0.25,
    ) -> None:
        self.listeners = listeners
        self.max_start_retries = max(1, max_start_retries)
        self.initial_backoff = initial_backoff

    async def _start_with_backoff(self, listener: ManagedListener) -> None:
        backoff = self.initial_backoff
        for attempt in range(1, self.max_start_retries + 1):
            try:
                await listener.start()
                return
            except Exception as exc:
                if attempt == self.max_start_retries:
                    raise
                logger.warning(
                    "Listener %s failed to start (attempt %d/%d): %s; retrying in %.2fs",
                    type(listener).__name__,
                    attempt,
                    self.max_start_retries,
                    exc,
                    backoff,
                )
                await asyncio.sleep(backoff)
                backoff *= 2.0

    async def start_all(self) -> None:
        started: list[ManagedListener] = []
        try:
            async with asyncio.TaskGroup() as tg:
                for listener in self.listeners:
                    tg.create_task(self._start_and_track(listener, started))
        except Exception:
            for listener in reversed(started):
                with contextlib.suppress(Exception):
                    await listener.stop()
            raise

    async def _start_and_track(
        self, listener: ManagedListener, started: list[ManagedListener]
    ) -> None:
        await self._start_with_backoff(listener)
        started.append(listener)

    async def stop_all(self) -> None:
        for listener in reversed(self.listeners):
            try:
                await listener.stop()
            except Exception as exc:
                logger.warning("Error stopping listener %s: %s", type(listener).__name__, exc)

    async def run_forever(self, stop_event: asyncio.Event) -> None:
        await self.start_all()
        try:
            await stop_event.wait()
        finally:
            await self.stop_all()
