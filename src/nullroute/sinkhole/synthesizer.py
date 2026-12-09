"""Sinkhole response synthesizer supporting all five blocking modes."""

from __future__ import annotations

from enum import StrEnum

from nullroute.dnswire import (
    AAAARecord,
    ARecord,
    Message,
    Rcode,
    ResourceRecord,
    RRClass,
    RRType,
)


class BlockingMode(StrEnum):
    NULL = "null"
    NXDOMAIN = "nxdomain"
    REFUSED = "refused"
    NODATA = "nodata"
    CUSTOM = "custom"


def synthesize_blocked_reply(
    query: Message,
    *,
    mode: BlockingMode | str = BlockingMode.NULL,
    ttl: int = 300,
    custom_ipv4: str = "0.0.0.0",
    custom_ipv6: str = "::",
) -> Message:
    """Build a synthetic blocked DNS response according to the configured mode."""
    bmode = BlockingMode(mode)
    if not query.questions:
        return Message.make_response(query, rcode=Rcode.NOERROR)

    q = query.questions[0]

    if bmode == BlockingMode.NXDOMAIN:
        return Message.make_response(query, rcode=Rcode.NXDOMAIN)

    if bmode == BlockingMode.REFUSED:
        return Message.make_response(query, rcode=Rcode.REFUSED)

    if bmode == BlockingMode.NODATA:
        return Message.make_response(query, rcode=Rcode.NOERROR)

    # NULL or CUSTOM mode:
    # Answer HTTPS (65) / SVCB and other non-A/AAAA types with NODATA (empty NOERROR).
    ipv4 = "0.0.0.0" if bmode == BlockingMode.NULL else custom_ipv4
    ipv6 = "::" if bmode == BlockingMode.NULL else custom_ipv6

    answers: list[ResourceRecord] = []
    if q.qtype == RRType.A:
        answers.append(
            ResourceRecord(
                name=q.qname,
                rtype=RRType.A,
                rclass=RRClass.IN,
                ttl=ttl,
                rdata=ARecord(address=ipv4),
            )
        )
    elif q.qtype == RRType.AAAA:
        answers.append(
            ResourceRecord(
                name=q.qname,
                rtype=RRType.AAAA,
                rclass=RRClass.IN,
                ttl=ttl,
                rdata=AAAARecord(address=ipv6),
            )
        )

    return Message.make_response(query, rcode=Rcode.NOERROR, answers=answers)
