"""Hand-written RFC 1035 DNS wire parser and serializer (zero external dependencies)."""

from nullroute.dnswire.constants import (
    HEADER_LEN,
    MAX_COMPRESSION_HOPS,
    MAX_LABEL_LEN,
    MAX_NAME_WIRE_LEN,
    MAX_UDP_PAYLOAD,
    Opcode,
    Rcode,
    RRClass,
    RRType,
)
from nullroute.dnswire.edns import OptOption, OptRecord, find_opt, max_udp_size
from nullroute.dnswire.errors import (
    InvalidRdata,
    LabelTooLong,
    NameTooLong,
    PointerLoop,
    PointerOutOfRange,
    ReservedLabelType,
    ShortBuffer,
    WireError,
    make_formerr_reply,
)
from nullroute.dnswire.header import Header
from nullroute.dnswire.message import Message, peek_question, rewrite_wire_id
from nullroute.dnswire.name import equal_names, read_name, write_name
from nullroute.dnswire.question import Question
from nullroute.dnswire.rdata import (
    AAAARecord,
    ARecord,
    MXRecord,
    NameRecord,
    ParsedRdata,
    RawRdata,
    SOARecord,
    TXTRecord,
)
from nullroute.dnswire.rr import ResourceRecord
from nullroute.dnswire.ttl import decrement_ttls, min_ttl, set_all_ttls

__all__ = [
    "AAAARecord",
    "ARecord",
    "HEADER_LEN",
    "Header",
    "InvalidRdata",
    "LabelTooLong",
    "MAX_COMPRESSION_HOPS",
    "MAX_LABEL_LEN",
    "MAX_NAME_WIRE_LEN",
    "MAX_UDP_PAYLOAD",
    "MXRecord",
    "Message",
    "NameRecord",
    "NameTooLong",
    "Opcode",
    "OptOption",
    "OptRecord",
    "ParsedRdata",
    "PointerLoop",
    "PointerOutOfRange",
    "Question",
    "RawRdata",
    "Rcode",
    "RRClass",
    "RRType",
    "ReservedLabelType",
    "ResourceRecord",
    "SOARecord",
    "ShortBuffer",
    "TXTRecord",
    "WireError",
    "decrement_ttls",
    "equal_names",
    "find_opt",
    "make_formerr_reply",
    "max_udp_size",
    "min_ttl",
    "peek_question",
    "read_name",
    "rewrite_wire_id",
    "set_all_ttls",
    "write_name",
]
