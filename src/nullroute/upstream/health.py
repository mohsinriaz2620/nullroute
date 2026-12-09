"""Upstream health tracker with EWMA RTT and failure circuit-breaker."""

from __future__ import annotations

import time
from dataclasses import dataclass


@dataclass(slots=True)
class UpstreamHealth:
    uri: str
    ewma_rtt_ms: float = 0.0
    consecutive_failures: int = 0
    total_queries: int = 0
    total_failures: int = 0
    down_until: float = 0.0
    failure_threshold: int = 3
    cooldown_seconds: float = 30.0

    def is_healthy(self, now: float | None = None) -> bool:
        current = now if now is not None else time.monotonic()
        return current >= self.down_until

    def record_success(self, rtt_ms: float) -> None:
        self.total_queries += 1
        self.consecutive_failures = 0
        self.down_until = 0.0
        if self.ewma_rtt_ms == 0.0:
            self.ewma_rtt_ms = rtt_ms
        else:
            self.ewma_rtt_ms = 0.25 * rtt_ms + 0.75 * self.ewma_rtt_ms

    def record_failure(self, now: float | None = None) -> None:
        self.total_queries += 1
        self.total_failures += 1
        self.consecutive_failures += 1
        if self.consecutive_failures >= self.failure_threshold:
            current = now if now is not None else time.monotonic()
            self.down_until = current + self.cooldown_seconds
