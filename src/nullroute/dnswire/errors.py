"""DNS wire-format exceptions and FORMERR helper."""

from __future__ import annotations

import struct

from nullroute.dnswire.constants import HEADER_LEN, Rcode


class WireError(Exception):
    """Base exception for any malformed DNS wire message."""


class ShortBuffer(WireError):
    """Raised when the wire buffer ends unexpectedly."""


class PointerLoop(WireError):
    """Raised when DNS name compression enters a cycle or exceeds the hop limit."""


class PointerOutOfRange(WireError):
    """Raised when a compression pointer targets an offset outside the message buffer."""


class LabelTooLong(WireError):
    """Raised when a DNS label exceeds 63 octets."""


class NameTooLong(WireError):
    """Raised when a decoded DNS wire name exceeds 255 octets."""


class ReservedLabelType(WireError):
    """Raised when a label length octet uses reserved prefix bits (01 or 10)."""


class InvalidRdata(WireError):
    """Raised when RDATA length or contents violate the record type format."""


_HEADER_STRUCT = struct.Struct("!6H")


def make_formerr_reply(raw: bytes) -> bytes | None:
    """Build a minimal FORMERR reply from a malformed DNS wire packet.

    If fewer than 12 bytes are present, returns None because there is no valid
    DNS header ID to echo back.
    """
    if len(raw) < HEADER_LEN:
        return None
    msg_id, req_flags, _, _, _, _ = _HEADER_STRUCT.unpack_from(raw, 0)
    opcode = (req_flags >> 11) & 0x0F
    rd = (req_flags >> 8) & 0x01
    resp_flags = (1 << 15) | (opcode << 11) | (rd << 8) | int(Rcode.FORMERR)
    return _HEADER_STRUCT.pack(msg_id, resp_flags, 0, 0, 0, 0)
