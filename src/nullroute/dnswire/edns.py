"""EDNS(0) OPT pseudo-RR helpers (RFC 6891)."""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from nullroute.dnswire.constants import MAX_UDP_PAYLOAD, RRType
from nullroute.dnswire.errors import InvalidRdata
from nullroute.dnswire.rdata import RawRdata
from nullroute.dnswire.rr import ResourceRecord

if TYPE_CHECKING:
    from nullroute.dnswire.message import Message

_OPT_HEADER = struct.Struct("!2H")


@dataclass(slots=True)
class OptOption:
    code: int
    data: bytes = b""


@dataclass(slots=True)
class OptRecord:
    """Decoded EDNS(0) OPT pseudo-resource record."""

    udp_size: int = 1232
    ext_rcode: int = 0
    version: int = 0
    flags: int = 0  # DO bit is 0x8000
    options: list[OptOption] = field(default_factory=list)

    @property
    def dnssec_ok(self) -> bool:
        return bool(self.flags & 0x8000)

    @classmethod
    def from_rr(cls, rr: ResourceRecord) -> OptRecord:
        if rr.rtype != RRType.OPT:
            raise InvalidRdata(f"Expected OPT RR (41), got {rr.rtype}")
        raw = rr.rdata.data if isinstance(rr.rdata, RawRdata) else bytes(rr.rdata)  # type: ignore[arg-type]
        ext_rcode = (rr.ttl >> 24) & 0xFF
        version = (rr.ttl >> 16) & 0xFF
        flags = rr.ttl & 0xFFFF
        options: list[OptOption] = []
        pos = 0
        while pos < len(raw):
            if pos + _OPT_HEADER.size > len(raw):
                raise InvalidRdata("Truncated EDNS option header")
            code, opt_len = _OPT_HEADER.unpack_from(raw, pos)
            pos += _OPT_HEADER.size
            if pos + opt_len > len(raw):
                raise InvalidRdata("EDNS option data exceeds OPT RDLENGTH")
            options.append(OptOption(code=code, data=raw[pos : pos + opt_len]))
            pos += opt_len
        return cls(
            udp_size=rr.rclass,
            ext_rcode=ext_rcode,
            version=version,
            flags=flags,
            options=options,
        )

    def to_rr(self) -> ResourceRecord:
        payload = bytearray()
        for opt in self.options:
            payload.extend(_OPT_HEADER.pack(opt.code & 0xFFFF, len(opt.data) & 0xFFFF))
            payload.extend(opt.data)
        ttl = (
            ((self.ext_rcode & 0xFF) << 24)
            | ((self.version & 0xFF) << 16)
            | (self.flags & 0xFFFF)
        )
        return ResourceRecord(
            name=".",
            rtype=RRType.OPT,
            rclass=self.udp_size & 0xFFFF,
            ttl=ttl,
            rdata=RawRdata(data=bytes(payload)),
        )


def find_opt(msg: Message) -> OptRecord | None:
    """Return the first OPT record from the Additional section, if present."""
    for rr in msg.additionals:
        if rr.rtype == RRType.OPT:
            return OptRecord.from_rr(rr)
    return None


def max_udp_size(msg: Message) -> int:
    """Return the client/server advertised max UDP payload size, defaulting to 512."""
    opt = find_opt(msg)
    if opt is None:
        return MAX_UDP_PAYLOAD
    return max(MAX_UDP_PAYLOAD, opt.udp_size)
