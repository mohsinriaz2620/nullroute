"""Per-IP sliding-window rate limiter for login attempts (5 failures/min -> HTTP 429)."""

from __future__ import annotations

import time
from collections import deque


class LoginRateLimiter:
    """Tracks failed login timestamps per client IP within a sliding window."""

    def __init__(self, *, max_attempts: int = 5, window_seconds: float = 60.0) -> None:
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._attempts: dict[str, deque[float]] = {}

    def _prune(self, ip: str, now: float) -> deque[float]:
        q = self._attempts.get(ip)
        if q is None:
            q = deque()
            self._attempts[ip] = q
        cutoff = now - self.window_seconds
        while q and q[0] <= cutoff:
            q.popleft()
        return q

    def is_limited(self, ip: str, *, now: float | None = None) -> bool:
        current = now if now is not None else time.monotonic()
        q = self._prune(ip, current)
        return len(q) >= self.max_attempts

    def record_failure(self, ip: str, *, now: float | None = None) -> bool:
        """Record a failed attempt; returns True if the IP is now rate-limited."""
        current = now if now is not None else time.monotonic()
        q = self._prune(ip, current)
        q.append(current)
        return len(q) >= self.max_attempts

    def reset(self, ip: str) -> None:
        self._attempts.pop(ip, None)
