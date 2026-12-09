"""Packet Inspector / Diagnostics query endpoint with header breakdown and hex dump."""

from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends

from nullroute.api.deps import get_current_session, get_nullroute_app
from nullroute.api.schemas import (
    AnswerRecordInfo,
    DiagnosticsQueryRequest,
    DiagnosticsQueryResponse,
    ParsedHeaderInfo,
)
from nullroute.dnswire import (
    AAAARecord,
    ARecord,
    Message,
    MXRecord,
    NameRecord,
    RawRdata,
    Rcode,
    RRType,
    SOARecord,
    TXTRecord,
    WireError,
)
from nullroute.storage.repo_users import SessionInfo

if TYPE_CHECKING:
    from nullroute.app import NullRouteApp

router = APIRouter(prefix="/api/diagnostics", tags=["diagnostics"])


def _format_rdata(rdata: object) -> str:
    if isinstance(rdata, (ARecord, AAAARecord)):
        return rdata.address
    if isinstance(rdata, NameRecord):
        return rdata.target
    if isinstance(rdata, MXRecord):
        return f"{rdata.preference} {rdata.exchange}"
    if isinstance(rdata, SOARecord):
        return f"{rdata.mname} {rdata.rname} {rdata.serial}"
    if isinstance(rdata, TXTRecord):
        return " ".join(s.decode("utf-8", errors="replace") for s in rdata.strings)
    if isinstance(rdata, RawRdata):
        return rdata.data.hex()
    return str(rdata)


def _rtype_name(rtype: int) -> str:
    try:
        return RRType(rtype).name
    except ValueError:
        return f"TYPE{rtype}"


def _rcode_name(rcode: int) -> str:
    try:
        return Rcode(rcode).name
    except ValueError:
        return f"RCODE{rcode}"


def _format_hex_dump(wire: bytes) -> str:
    lines: list[str] = []
    for off in range(0, len(wire), 16):
        chunk = wire[off : off + 16]
        hex_part = " ".join(f"{b:02x}" for b in chunk)
        ascii_part = "".join(chr(b) if 32 <= b <= 126 else "." for b in chunk)
        lines.append(f"{off:04x}  {hex_part:<47}  {ascii_part}")
    return "\n".join(lines)


@router.post("/query", response_model=DiagnosticsQueryResponse)
async def diagnostics_query(
    body: DiagnosticsQueryRequest,
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> DiagnosticsQueryResponse:
    qtype = RRType[body.type]
    decision = await nullroute.pipeline.resolve_with_trace(
        body.name, qtype=qtype, skip_cache=body.skip_cache
    )

    parsed_header: ParsedHeaderInfo | None = None
    answers: list[AnswerRecordInfo] = []
    msg = decision.reply_message
    if msg is None and decision.reply_wire:
        try:
            msg = Message.unpack(decision.reply_wire)
        except WireError:
            msg = None

    if msg is not None:
        h = msg.header
        parsed_header = ParsedHeaderInfo(
            id=h.id,
            qr=h.qr,
            opcode=h.opcode,
            aa=h.aa,
            tc=h.tc,
            rd=h.rd,
            ra=h.ra,
            z=h.z,
            ad=h.ad,
            cd=h.cd,
            rcode=h.rcode,
            qdcount=h.qdcount,
            ancount=h.ancount,
            nscount=h.nscount,
            arcount=h.arcount,
            raw_hex=h.pack().hex(),
        )
        answers = [
            AnswerRecordInfo(
                name=rr.name,
                rtype=_rtype_name(rr.rtype),
                ttl=rr.ttl,
                data=_format_rdata(rr.rdata),
            )
            for rr in msg.answers
        ]

    return DiagnosticsQueryResponse(
        qname=decision.qname,
        qtype=body.type,
        action=decision.action.value,
        reason=decision.reason,
        rcode=_rcode_name(decision.rcode),
        matched_rule=decision.matched_rule,
        cname_chain=decision.cname_chain,
        upstream=decision.upstream,
        stage_timings_ms={k: round(v, 3) for k, v in decision.stage_timings_ms.items()},
        total_ms=round(decision.total_ms, 3),
        header=parsed_header,
        answers=answers,
        hex_dump=_format_hex_dump(decision.reply_wire) if decision.reply_wire else "",
    )
