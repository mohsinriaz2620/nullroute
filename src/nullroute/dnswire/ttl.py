"""TTL manipulation helpers for DNS messages (skipping OPT pseudo-RRs)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nullroute.dnswire.constants import RRType

if TYPE_CHECKING:
    from nullroute.dnswire.message import Message
    from nullroute.dnswire.rr import ResourceRecord


def _cacheable_rrs(msg: Message) -> list[ResourceRecord]:
    return [
        rr
        for rr in (*msg.answers, *msg.authorities, *msg.additionals)
        if rr.rtype != RRType.OPT
    ]


def decrement_ttls(msg: Message, elapsed_seconds: float, *, floor: int = 1) -> None:
    """Decrement TTLs on all non-OPT records by elapsed_seconds (clamped to floor)."""
    dec = max(0, int(elapsed_seconds))
    if dec == 0:
        return
    for rr in _cacheable_rrs(msg):
        if rr.ttl > 0:
            rr.ttl = max(floor, rr.ttl - dec)


def min_ttl(msg: Message, *, default: int = 0) -> int:
    """Return the minimum TTL across non-OPT resource records in msg."""
    ttls = [rr.ttl for rr in _cacheable_rrs(msg)]
    if not ttls:
        return default
    return min(ttls)


def set_all_ttls(msg: Message, ttl: int) -> None:
    """Set the TTL on all non-OPT resource records in msg."""
    clamped = max(0, ttl) & 0xFFFFFFFF
    for rr in _cacheable_rrs(msg):
        rr.ttl = clamped
