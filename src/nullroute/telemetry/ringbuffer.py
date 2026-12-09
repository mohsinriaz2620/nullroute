"""Non-blocking fixed-size ring buffer for DNS query telemetry events."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass


@dataclass(slots=True)
class QueryEvent:
    ts: float
    client_ip: str
    transport: str
    qname: str
    qtype: int
    action: str
    rcode: int
    reason: str
    matched_rule: str | None
    list_id: int | None
    cname_chain: list[str]
    upstream: str | None
    latency_ms: float


class TelemetryRingBuffer:
    """Bounded deque(maxlen=8192) that never blocks the DNS hot path."""

    def __init__(self, maxlen: int = 8192) -> None:
        self._buf: deque[QueryEvent] = deque(maxlen=maxlen)
        self.dropped: int = 0

    def push(self, event: QueryEvent) -> None:
        if len(self._buf) == self._buf.maxlen:
            self.dropped += 1
        self._buf.append(event)

    def drain(self, max_items: int = 500) -> list[QueryEvent]:
        items: list[QueryEvent] = []
        while self._buf and len(items) < max_items:
            items.append(self._buf.popleft())
        return items

    def __len__(self) -> int:
        return len(self._buf)
