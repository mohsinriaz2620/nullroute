"""Non-blocking telemetry collector and batched SQLite writer task."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from collections.abc import Callable

from nullroute.pipeline.decision import Action, Decision
from nullroute.storage.repo_logs import LogsRepo, QueryLogRow
from nullroute.storage.repo_threats import ThreatsRepo
from nullroute.telemetry.metrics import (
    BLOCKED_TOTAL,
    CACHE_HITS_TOTAL,
    FILTER_LOOKUP_DURATION_SECONDS,
    QUERIES_TOTAL,
    QUERY_DURATION_SECONDS,
    UPSTREAM_RTT_SECONDS,
)
from nullroute.telemetry.privacy import PrivacyLevel, mask_client_ip
from nullroute.telemetry.ringbuffer import QueryEvent, TelemetryRingBuffer
from nullroute.telemetry.stats import LiveStats
from nullroute.threats import ThreatDetector, ThreatEvent
from nullroute.threats.detector import with_client

logger = logging.getLogger(__name__)


class TelemetryCollector:
    """Receives decisions from the DNS pipeline without blocking the hot path."""

    def __init__(
        self,
        *,
        ringbuffer: TelemetryRingBuffer,
        stats: LiveStats,
        privacy: PrivacyLevel | str = PrivacyLevel.ANONYMIZED,
        name_for: Callable[[str], str | None] | None = None,
    ) -> None:
        self.ringbuffer = ringbuffer
        self.stats = stats
        self.privacy = PrivacyLevel(privacy)
        self.name_for = name_for
        self.detector = ThreatDetector()
        self.pending_threats: list[ThreatEvent] = []

    def record_decision(self, decision: Decision) -> None:
        QUERIES_TOTAL.labels(transport=decision.transport, action=decision.action.value).inc()
        QUERY_DURATION_SECONDS.observe(decision.total_ms / 1000.0)

        if "filter" in decision.stage_timings_ms:
            FILTER_LOOKUP_DURATION_SECONDS.observe(decision.stage_timings_ms["filter"] / 1000.0)
        if "upstream" in decision.stage_timings_ms and decision.upstream:
            UPSTREAM_RTT_SECONDS.labels(upstream=decision.upstream).observe(
                decision.stage_timings_ms["upstream"] / 1000.0
            )
        if decision.action in (Action.BLOCKED, Action.BLOCKED_CNAME):
            BLOCKED_TOTAL.labels(reason=decision.reason.split(":")[0]).inc()
        elif decision.action == Action.CACHED:
            CACHE_HITS_TOTAL.labels(kind="fresh").inc()
        elif decision.action == Action.STALE:
            CACHE_HITS_TOTAL.labels(kind="stale").inc()

        masked_ip = mask_client_ip(decision.client_ip, self.privacy)
        include_details = self.privacy != PrivacyLevel.COUNTERS
        event = QueryEvent(
            ts=time.time(),
            client_ip=masked_ip,
            transport=decision.transport,
            qname=decision.qname,
            qtype=decision.qtype,
            action=decision.action.value,
            rcode=decision.rcode,
            reason=decision.reason,
            matched_rule=decision.matched_rule,
            list_id=decision.list_id,
            cname_chain=list(decision.cname_chain),
            upstream=decision.upstream,
            latency_ms=decision.total_ms,
        )
        # Names identify a device, so they are shown only when full addresses are.
        show_name = self.privacy == PrivacyLevel.FULL and self.name_for is not None
        client_name = self.name_for(decision.client_ip) if show_name and self.name_for else None
        self.stats.record(event, include_details=include_details, client_name=client_name)
        if include_details:
            self.ringbuffer.push(event)
            if decision.qtype:
                found = self.detector.observe(
                    decision.client_ip,
                    decision.qname,
                    decision.rcode,
                    blocked=decision.action in (Action.BLOCKED, Action.BLOCKED_CNAME),
                )
                self.pending_threats.extend(with_client(t, masked_ip) for t in found)


class TelemetryWriter:
    """Background task flushing telemetry ringbuffer events to SQLite in batches."""

    def __init__(
        self,
        ringbuffer: TelemetryRingBuffer,
        logs_repo: LogsRepo,
        *,
        flush_interval: float = 5.0,
        batch_size: int = 500,
        collector: TelemetryCollector | None = None,
        threats_repo: ThreatsRepo | None = None,
    ) -> None:
        self.ringbuffer = ringbuffer
        self.logs_repo = logs_repo
        self.flush_interval = flush_interval
        self.batch_size = batch_size
        self.collector = collector
        self.threats_repo = threats_repo
        self._task: asyncio.Task[None] | None = None
        self._stop_event = asyncio.Event()

    def start(self) -> None:
        if self._task is None:
            self._stop_event.clear()
            self._task = asyncio.create_task(self._run())

    async def flush_threats(self) -> None:
        if self.collector is None or self.threats_repo is None:
            return
        pending, self.collector.pending_threats = self.collector.pending_threats, []
        if pending:
            await self.threats_repo.insert_batch(pending)

    async def flush_once(self) -> int:
        events = self.ringbuffer.drain(self.batch_size)
        if not events:
            return 0
        rows = [
            QueryLogRow(
                ts=e.ts,
                client_ip=e.client_ip,
                transport=e.transport,
                qname=e.qname,
                qtype=e.qtype,
                action=e.action,
                rcode=e.rcode,
                reason=e.reason,
                matched_rule=e.matched_rule,
                list_id=e.list_id,
                cname_chain=e.cname_chain,
                upstream=e.upstream,
                latency_ms=e.latency_ms,
            )
            for e in events
        ]
        await self.logs_repo.insert_batch(rows)
        return len(rows)

    async def _run(self) -> None:
        while not self._stop_event.is_set():
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._stop_event.wait(), timeout=self.flush_interval)
            try:
                while await self.flush_once() >= self.batch_size:
                    pass
                await self.flush_threats()
            except Exception:
                logger.exception("Failed flushing telemetry batch to SQLite")

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task is not None:
            await self._task
            self._task = None
        # Final drain
        try:
            while await self.flush_once() > 0:
                pass
            await self.flush_threats()
        except Exception:
            logger.exception("Error during final telemetry flush")
