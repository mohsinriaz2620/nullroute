"""Client metadata passed by every DNS transport into the pipeline."""

from __future__ import annotations

import time
from dataclasses import dataclass, field


@dataclass(slots=True)
class ClientInfo:
    ip: str
    transport: str  # "udp" | "tcp" | "dot" | "doh" | "internal"
    received_at: float = field(default_factory=time.monotonic)
