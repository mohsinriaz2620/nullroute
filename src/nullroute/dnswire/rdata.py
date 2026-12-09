"""Typed RDATA unpacking and packing per RFC 1035 and RFC 3597."""

from __future__ import annotations

import ipaddress
import struct
from dataclasses import dataclass

from nullroute.dnswire.constants import RRType
from nullroute.dnswire.errors import InvalidRdata, ShortBuffer
from nullroute.dnswire.name import read_name, write_name

_MX_PREF = struct.Struct("!H")
_SOA_TIMERS = struct.Struct("!5I")


@dataclass(slots=True)
class ARecord:
    address: str


@dataclass(slots=True)
class AAAARecord:
    address: str


@dataclass(slots=True)
class NameRecord:
    """Used for CNAME, NS, and PTR RDATA."""

    target: str


@dataclass(slots=True)
class MXRecord:
    preference: int
    exchange: str


@dataclass(slots=True)
class SOARecord:
    mname: str
    rname: str
    serial: int
    refresh: int
    retry: int
    expire: int
    minimum: int


@dataclass(slots=True)
class TXTRecord:
    strings: tuple[bytes, ...]


@dataclass(slots=True)
class RawRdata:
    """Opaque RDATA for unknown/unparsed types (RFC 3597)."""

    data: bytes


type ParsedRdata = (
    ARecord | AAAARecord | NameRecord | MXRecord | SOARecord | TXTRecord | RawRdata
)


def unpack_rdata(
    rtype: int,
    buf: bytes | bytearray | memoryview,
    offset: int,
    rdlength: int,
) -> ParsedRdata:
    """Unpack RDATA for known RR types; return RawRdata for unknown types (RFC 3597)."""
    end = offset + rdlength
    if end > len(buf):
        raise ShortBuffer(f"RDATA end {end} exceeds buffer length {len(buf)}")

    if rtype == RRType.A:
        if rdlength != 4:
            raise InvalidRdata(f"A RDATA length must be 4, got {rdlength}")
        addr = str(ipaddress.IPv4Address(bytes(buf[offset:end])))
        return ARecord(address=addr)

    if rtype == RRType.AAAA:
        if rdlength != 16:
            raise InvalidRdata(f"AAAA RDATA length must be 16, got {rdlength}")
        addr = str(ipaddress.IPv6Address(bytes(buf[offset:end])))
        return AAAARecord(address=addr)

    if rtype in (RRType.CNAME, RRType.NS, RRType.PTR):
        if rdlength == 0:
            raise InvalidRdata("Name RDATA cannot be empty")
        # Restrict slice view to the message up to `end` so a pointer cannot jump past RDATA
        # into unrelated trailing bytes beyond `end` unless it's earlier in the message.
        target, next_pos = read_name(memoryview(buf)[:end], offset)
        if next_pos != end:
            raise InvalidRdata(
                f"Trailing bytes in {RRType(rtype).name} RDATA: ended at {next_pos}, expected {end}"
            )
        return NameRecord(target=target)

    if rtype == RRType.MX:
        if rdlength < 3:
            raise InvalidRdata(f"MX RDATA too short: {rdlength}")
        (pref,) = _MX_PREF.unpack_from(buf, offset)
        exchange, next_pos = read_name(memoryview(buf)[:end], offset + 2)
        if next_pos != end:
            raise InvalidRdata(f"Trailing bytes in MX RDATA: ended at {next_pos}, expected {end}")
        return MXRecord(preference=pref, exchange=exchange)

    if rtype == RRType.SOA:
        view = memoryview(buf)[:end]
        mname, pos = read_name(view, offset)
        rname, pos = read_name(view, pos)
        if pos + _SOA_TIMERS.size != end:
            raise InvalidRdata(
                f"SOA RDATA timer section mismatch: pos={pos}, end={end}"
            )
        serial, refresh, retry, expire, minimum = _SOA_TIMERS.unpack_from(buf, pos)
        return SOARecord(
            mname=mname,
            rname=rname,
            serial=serial,
            refresh=refresh,
            retry=retry,
            expire=expire,
            minimum=minimum,
        )

    if rtype == RRType.TXT:
        if rdlength == 0:
            raise InvalidRdata("TXT RDATA must contain at least one character-string")
        chunks: list[bytes] = []
        pos = offset
        while pos < end:
            slen = buf[pos]
            pos += 1
            if pos + slen > end:
                raise InvalidRdata("TXT character-string exceeds RDLENGTH")
            chunks.append(bytes(buf[pos : pos + slen]))
            pos += slen
        return TXTRecord(strings=tuple(chunks))

    return RawRdata(data=bytes(buf[offset:end]))


def pack_rdata(
    buf: bytearray,
    rtype: int,
    rdata: ParsedRdata | bytes,
    compression: dict[str, int] | None = None,
) -> None:
    """Pack RDATA into buf. Unknown/RawRdata bytes are emitted verbatim without compression."""
    if isinstance(rdata, bytes):
        buf.extend(rdata)
        return

    if isinstance(rdata, RawRdata):
        buf.extend(rdata.data)
        return

    if isinstance(rdata, ARecord):
        buf.extend(ipaddress.IPv4Address(rdata.address).packed)
        return

    if isinstance(rdata, AAAARecord):
        buf.extend(ipaddress.IPv6Address(rdata.address).packed)
        return

    if isinstance(rdata, NameRecord):
        write_name(buf, rdata.target, compression)
        return

    if isinstance(rdata, MXRecord):
        buf.extend(_MX_PREF.pack(rdata.preference & 0xFFFF))
        write_name(buf, rdata.exchange, compression)
        return

    if isinstance(rdata, SOARecord):
        write_name(buf, rdata.mname, compression)
        write_name(buf, rdata.rname, compression)
        buf.extend(
            _SOA_TIMERS.pack(
                rdata.serial & 0xFFFFFFFF,
                rdata.refresh & 0xFFFFFFFF,
                rdata.retry & 0xFFFFFFFF,
                rdata.expire & 0xFFFFFFFF,
                rdata.minimum & 0xFFFFFFFF,
            )
        )
        return

    if isinstance(rdata, TXTRecord):
        for chunk in rdata.strings:
            if len(chunk) > 255:
                raise InvalidRdata(f"TXT string length {len(chunk)} exceeds 255")
            buf.append(len(chunk))
            buf.extend(chunk)
        return

    raise InvalidRdata(f"Unsupported RDATA object for type {rtype}: {type(rdata)!r}")
