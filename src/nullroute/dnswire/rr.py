"""RFC 1035 §4.1.3 DNS Resource Record (RR) packing and unpacking."""

from __future__ import annotations

import struct
from dataclasses import dataclass

from nullroute.dnswire.constants import RRClass
from nullroute.dnswire.errors import ShortBuffer
from nullroute.dnswire.name import read_name, write_name
from nullroute.dnswire.rdata import ParsedRdata, pack_rdata, unpack_rdata

_RR_FIXED = struct.Struct("!HHIH")


@dataclass(slots=True)
class ResourceRecord:
    """A single DNS Resource Record."""

    name: str
    rtype: int
    rclass: int = RRClass.IN
    ttl: int = 0
    rdata: ParsedRdata | bytes = b""

    @classmethod
    def unpack(cls, buf: bytes | bytearray | memoryview, offset: int) -> tuple[ResourceRecord, int]:
        """Unpack a ResourceRecord starting at offset."""
        name, pos = read_name(buf, offset)
        if pos + _RR_FIXED.size > len(buf):
            raise ShortBuffer(
                f"Need {_RR_FIXED.size} bytes for RR header fields at {pos}, have {len(buf)}"
            )
        rtype, rclass, ttl, rdlength = _RR_FIXED.unpack_from(buf, pos)
        rdata_start = pos + _RR_FIXED.size
        rdata_end = rdata_start + rdlength
        if rdata_end > len(buf):
            raise ShortBuffer(
                f"RR RDLENGTH {rdlength} at {rdata_start} exceeds buffer length {len(buf)}"
            )
        parsed = unpack_rdata(rtype, buf, rdata_start, rdlength)
        return cls(name=name, rtype=rtype, rclass=rclass, ttl=ttl, rdata=parsed), rdata_end

    def pack(self, buf: bytearray, compression: dict[str, int] | None = None) -> None:
        """Pack the ResourceRecord into buf, computing RDLENGTH dynamically."""
        write_name(buf, self.name, compression)
        header_pos = len(buf)
        buf.extend(_RR_FIXED.pack(self.rtype & 0xFFFF, self.rclass & 0xFFFF, self.ttl & 0xFFFFFFFF, 0))
        rdata_start = len(buf)
        pack_rdata(buf, self.rtype, self.rdata, compression)
        rdlength = len(buf) - rdata_start
        struct.pack_into("!H", buf, header_pos + 8, rdlength)
