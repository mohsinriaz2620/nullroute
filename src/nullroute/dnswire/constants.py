"""RFC 1035 and extension DNS protocol constants."""

from enum import IntEnum


class RRType(IntEnum):
    """DNS Resource Record types."""

    A = 1
    NS = 2
    CNAME = 5
    SOA = 6
    PTR = 12
    MX = 15
    TXT = 16
    AAAA = 28
    OPT = 41
    HTTPS = 65
    ANY = 255


class RRClass(IntEnum):
    """DNS Resource Record classes."""

    IN = 1
    CH = 3
    HS = 4
    ANY = 255


class Opcode(IntEnum):
    """DNS Header Opcode values (4 bits)."""

    QUERY = 0
    IQUERY = 1
    STATUS = 2
    NOTIFY = 4
    UPDATE = 5


class Rcode(IntEnum):
    """DNS Header RCODE values (4 bits, plus extended via OPT)."""

    NOERROR = 0
    FORMERR = 1
    SERVFAIL = 2
    NXDOMAIN = 3
    NOTIMP = 4
    REFUSED = 5


MAX_UDP_PAYLOAD = 512
MAX_LABEL_LEN = 63
MAX_NAME_WIRE_LEN = 255
MAX_COMPRESSION_HOPS = 16
HEADER_LEN = 12
