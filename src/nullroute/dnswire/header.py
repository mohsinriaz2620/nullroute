"""RFC 1035 §4.1.1 12-byte DNS Header packing and unpacking."""

from __future__ import annotations

import struct
from dataclasses import dataclass

from nullroute.dnswire.constants import HEADER_LEN, Opcode, Rcode
from nullroute.dnswire.errors import ShortBuffer

_HEADER_STRUCT = struct.Struct("!6H")


@dataclass(slots=True)
class Header:
    """12-byte DNS message header."""

    id: int
    flags: int
    qdcount: int = 0
    ancount: int = 0
    nscount: int = 0
    arcount: int = 0

    @property
    def qr(self) -> int:
        return (self.flags >> 15) & 0x1

    @qr.setter
    def qr(self, value: int) -> None:
        self.flags = (self.flags & ~(1 << 15)) | ((value & 0x1) << 15)

    @property
    def opcode(self) -> int:
        return (self.flags >> 11) & 0xF

    @opcode.setter
    def opcode(self, value: int) -> None:
        self.flags = (self.flags & ~(0xF << 11)) | ((value & 0xF) << 11)

    @property
    def aa(self) -> int:
        return (self.flags >> 10) & 0x1

    @aa.setter
    def aa(self, value: int) -> None:
        self.flags = (self.flags & ~(1 << 10)) | ((value & 0x1) << 10)

    @property
    def tc(self) -> int:
        return (self.flags >> 9) & 0x1

    @tc.setter
    def tc(self, value: int) -> None:
        self.flags = (self.flags & ~(1 << 9)) | ((value & 0x1) << 9)

    @property
    def rd(self) -> int:
        return (self.flags >> 8) & 0x1

    @rd.setter
    def rd(self, value: int) -> None:
        self.flags = (self.flags & ~(1 << 8)) | ((value & 0x1) << 8)

    @property
    def ra(self) -> int:
        return (self.flags >> 7) & 0x1

    @ra.setter
    def ra(self, value: int) -> None:
        self.flags = (self.flags & ~(1 << 7)) | ((value & 0x1) << 7)

    @property
    def z(self) -> int:
        return (self.flags >> 6) & 0x1

    @z.setter
    def z(self, value: int) -> None:
        self.flags = (self.flags & ~(1 << 6)) | ((value & 0x1) << 6)

    @property
    def ad(self) -> int:
        return (self.flags >> 5) & 0x1

    @ad.setter
    def ad(self, value: int) -> None:
        self.flags = (self.flags & ~(1 << 5)) | ((value & 0x1) << 5)

    @property
    def cd(self) -> int:
        return (self.flags >> 4) & 0x1

    @cd.setter
    def cd(self, value: int) -> None:
        self.flags = (self.flags & ~(1 << 4)) | ((value & 0x1) << 4)

    @property
    def rcode(self) -> int:
        return self.flags & 0xF

    @rcode.setter
    def rcode(self, value: int) -> None:
        self.flags = (self.flags & ~0xF) | (value & 0xF)

    @classmethod
    def build(
        cls,
        *,
        id: int,
        qr: int = 0,
        opcode: int = Opcode.QUERY,
        aa: int = 0,
        tc: int = 0,
        rd: int = 1,
        ra: int = 0,
        z: int = 0,
        ad: int = 0,
        cd: int = 0,
        rcode: int = Rcode.NOERROR,
        qdcount: int = 0,
        ancount: int = 0,
        nscount: int = 0,
        arcount: int = 0,
    ) -> Header:
        """Construct a Header from individual flag bits and counts."""
        flags = (
            ((qr & 0x1) << 15)
            | ((opcode & 0xF) << 11)
            | ((aa & 0x1) << 10)
            | ((tc & 0x1) << 9)
            | ((rd & 0x1) << 8)
            | ((ra & 0x1) << 7)
            | ((z & 0x1) << 6)
            | ((ad & 0x1) << 5)
            | ((cd & 0x1) << 4)
            | (rcode & 0xF)
        )
        return cls(
            id=id & 0xFFFF,
            flags=flags,
            qdcount=qdcount & 0xFFFF,
            ancount=ancount & 0xFFFF,
            nscount=nscount & 0xFFFF,
            arcount=arcount & 0xFFFF,
        )

    @classmethod
    def unpack(cls, buf: bytes | bytearray | memoryview, offset: int = 0) -> tuple[Header, int]:
        """Unpack 12 bytes from buf starting at offset."""
        if offset < 0 or offset + HEADER_LEN > len(buf):
            raise ShortBuffer(
                f"Need {HEADER_LEN} bytes for DNS header at offset {offset}, have {len(buf)}"
            )
        msg_id, flags, qdcount, ancount, nscount, arcount = _HEADER_STRUCT.unpack_from(buf, offset)
        return cls(msg_id, flags, qdcount, ancount, nscount, arcount), offset + HEADER_LEN

    def pack(self) -> bytes:
        """Pack the 12-byte big-endian DNS header."""
        return _HEADER_STRUCT.pack(
            self.id & 0xFFFF,
            self.flags & 0xFFFF,
            self.qdcount & 0xFFFF,
            self.ancount & 0xFFFF,
            self.nscount & 0xFFFF,
            self.arcount & 0xFFFF,
        )
