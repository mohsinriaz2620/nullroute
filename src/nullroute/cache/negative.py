"""RFC 2308 negative caching TTL extraction from SOA Authority records."""

from __future__ import annotations

from nullroute.dnswire import Message, Rcode, RRType, SOARecord


def extract_negative_ttl(
    msg: Message,
    *,
    default_ttl: int = 60,
    max_ttl: int = 3600,
) -> int | None:
    """Return the negative cache TTL if msg is NXDOMAIN or NODATA, else None."""
    is_nxdomain = msg.header.rcode == Rcode.NXDOMAIN
    is_nodata = msg.header.rcode == Rcode.NOERROR and len(msg.answers) == 0
    if not (is_nxdomain or is_nodata):
        return None

    for rr in msg.authorities:
        if rr.rtype == RRType.SOA and isinstance(rr.rdata, SOARecord):
            neg = min(rr.ttl, rr.rdata.minimum, max_ttl)
            return max(5, neg) if neg > 0 else 0

    return min(default_ttl, max_ttl)
