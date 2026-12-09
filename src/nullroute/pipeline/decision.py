"""Pipeline decision model — single source of truth for logs, metrics, and diagnostics."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from nullroute.dnswire import Message


class Action(StrEnum):
    ALLOWED = "ALLOWED"
    BLOCKED = "BLOCKED"
    BLOCKED_CNAME = "BLOCKED_CNAME"
    CACHED = "CACHED"
    STALE = "STALE"
    ERROR = "ERROR"


@dataclass(slots=True)
class Decision:
    action: Action
    reason: str
    qname: str
    qtype: int
    rcode: int
    client_ip: str
    transport: str
    matched_rule: str | None = None
    list_id: int | None = None
    cname_chain: list[str] = field(default_factory=list)
    upstream: str | None = None
    stage_timings_ms: dict[str, float] = field(default_factory=dict)
    total_ms: float = 0.0
    reply_wire: bytes = b""
    reply_message: Message | None = None
