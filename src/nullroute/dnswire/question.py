"""RFC 1035 §4.1.2 DNS Question section packing and unpacking."""

from __future__ import annotations

import struct
from dataclasses import dataclass

from nullroute.dnswire.constants import RRClass, RRType
from nullroute.dnswire.errors import ShortBuffer
from nullroute.dnswire.name import read_name, write_name

_Q_TRAILER = struct.Struct("!2H")


@dataclass(slots=True)
class Question:
    """A single DNS question entry."""

    qname: str
    qtype: int = RRType.A
    qclass: int = RRClass.IN

    @classmethod
    def unpack(cls, buf: bytes | bytearray | memoryview, offset: int) -> tuple[Question, int]:
        """Unpack a Question starting at offset."""
        qname, next_offset = read_name(buf, offset)
        if next_offset + _Q_TRAILER.size > len(buf):
            raise ShortBuffer(
                f"Need {_Q_TRAILER.size} bytes for QTYPE/QCLASS at {next_offset}, have {len(buf)}"
            )
        qtype, qclass = _Q_TRAILER.unpack_from(buf, next_offset)
        return cls(qname=qname, qtype=qtype, qclass=qclass), next_offset + _Q_TRAILER.size

    def pack(self, buf: bytearray, compression: dict[str, int] | None = None) -> None:
        """Pack the Question into buf."""
        write_name(buf, self.qname, compression)
        buf.extend(_Q_TRAILER.pack(self.qtype & 0xFFFF, self.qclass & 0xFFFF))
