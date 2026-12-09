"""Daily SQLite query_log retention pruning task."""

from __future__ import annotations

import asyncio
import logging
import time

from nullroute.storage.repo_logs import LogsRepo

logger = logging.getLogger(__name__)


class RetentionTask:
    def __init__(
        self,
        logs_repo: LogsRepo,
        *,
        retention_days: int = 7,
        interval_seconds: float = 86400.0,
    ) -> None:
        self.logs_repo = logs_repo
        self.retention_days = max(1, retention_days)
        self.interval_seconds = interval_seconds
        self._task: asyncio.Task[None] | None = None

    async def prune_once(self) -> int:
        cutoff = time.time() - (self.retention_days * 86400)
        deleted = await self.logs_repo.delete_older_than(cutoff)
        if deleted:
            logger.info("Retention pruned %d old query_log rows", deleted)
        return deleted

    def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._loop())

    async def _loop(self) -> None:
        while True:
            try:
                await self.prune_once()
            except Exception:
                logger.exception("Retention prune failed")
            await asyncio.sleep(self.interval_seconds)

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
            self._task = None
