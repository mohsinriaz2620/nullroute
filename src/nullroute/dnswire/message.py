"""Complete RFC 1035 DNS Message packing, unpacking, fast-peek, and truncation."""

from __future__ import annotations

import struct
from dataclasses import dataclass, field

from nullroute.dnswire.constants import MAX_UDP_PAYLOAD, Rcode, RRType
from nullroute.dnswire.edns import OptRecord
from nullroute.dnswire.header import Header
from nullroute.dnswire.question import Question
from nullroute.dnswire.rr import ResourceRecord


@dataclass(slots=True)
class Message:
    """Parsed RFC 1035 DNS message."""

    header: Header
    questions: list[Question] = field(default_factory=list)
    answers: list[ResourceRecord] = field(default_factory=list)
    authorities: list[ResourceRecord] = field(default_factory=list)
    additionals: list[ResourceRecord] = field(default_factory=list)

    @classmethod
    def unpack(cls, buf: bytes | bytearray | memoryview) -> Message:
        """Unpack a complete DNS wire message."""
        header, pos = Header.unpack(buf, 0)
        questions: list[Question] = []
        for _ in range(header.qdcount):
            q, pos = Question.unpack(buf, pos)
            questions.append(q)

        answers: list[ResourceRecord] = []
        for _ in range(header.ancount):
            rr, pos = ResourceRecord.unpack(buf, pos)
            answers.append(rr)

        authorities: list[ResourceRecord] = []
        for _ in range(header.nscount):
            rr, pos = ResourceRecord.unpack(buf, pos)
            authorities.append(rr)

        additionals: list[ResourceRecord] = []
        for _ in range(header.arcount):
            rr, pos = ResourceRecord.unpack(buf, pos)
            additionals.append(rr)

        return cls(
            header=header,
            questions=questions,
            answers=answers,
            authorities=authorities,
            additionals=additionals,
        )

    def pack(self, *, compress: bool = True) -> bytes:
        """Serialize the message to DNS wire bytes, updating section counts."""
        self.header.qdcount = len(self.questions)
        self.header.ancount = len(self.answers)
        self.header.nscount = len(self.authorities)
        self.header.arcount = len(self.additionals)

        buf = bytearray(self.header.pack())
        compression: dict[str, int] | None = {} if compress else None

        for q in self.questions:
            q.pack(buf, compression)
        for rr in self.answers:
            rr.pack(buf, compression)
        for rr in self.authorities:
            rr.pack(buf, compression)
        for rr in self.additionals:
            rr.pack(buf, compression)

        return bytes(buf)

    @classmethod
    def make_response(
        cls,
        query: Message,
        *,
        rcode: int = Rcode.NOERROR,
        aa: int = 0,
        ra: int = 1,
        answers: list[ResourceRecord] | None = None,
        authorities: list[ResourceRecord] | None = None,
        additionals: list[ResourceRecord] | None = None,
        preserve_edns: bool = True,
        edns_udp_size: int = 1232,
    ) -> Message:
        """Create a response Message mirroring query ID, Opcode, RD, and Questions."""
        add_list = list(additionals) if additionals else []
        if (
            preserve_edns
            and any(rr.rtype == RRType.OPT for rr in query.additionals)
            and not any(rr.rtype == RRType.OPT for rr in add_list)
        ):
            add_list.append(OptRecord(udp_size=edns_udp_size).to_rr())

        hdr = Header.build(
            id=query.header.id,
            qr=1,
            opcode=query.header.opcode,
            aa=aa,
            tc=0,
            rd=query.header.rd,
            ra=ra,
            rcode=rcode,
            qdcount=len(query.questions),
            ancount=len(answers) if answers else 0,
            nscount=len(authorities) if authorities else 0,
            arcount=len(add_list),
        )
        return cls(
            header=hdr,
            questions=list(query.questions),
            answers=list(answers) if answers else [],
            authorities=list(authorities) if authorities else [],
            additionals=add_list,
        )

    def truncate(self, max_size: int = MAX_UDP_PAYLOAD) -> bytes:
        """Pack the message and trim sections if it exceeds max_size, setting TC=1."""
        packed = self.pack(compress=True)
        if len(packed) <= max_size:
            return packed

        # Work on shallow copies of sections so we don't mutate unexpectedly beyond trimming
        trimmed = Message(
            header=Header(
                id=self.header.id,
                flags=self.header.flags,
                qdcount=len(self.questions),
                ancount=len(self.answers),
                nscount=len(self.authorities),
                arcount=len(self.additionals),
            ),
            questions=list(self.questions),
            answers=list(self.answers),
            authorities=list(self.authorities),
            additionals=[rr for rr in self.additionals if rr.rtype == RRType.OPT],
        )
        trimmed.header.tc = 1

        # Drop non-OPT additionals first, then authorities, then answers from tail
        for section in (trimmed.authorities, trimmed.answers):
            while section:
                candidate = trimmed.pack(compress=True)
                if len(candidate) <= max_size:
                    return candidate
                section.pop()

        candidate = trimmed.pack(compress=True)
        if len(candidate) <= max_size:
            return candidate

        # If still over (e.g. tiny max_size), drop OPT too
        trimmed.additionals.clear()
        candidate = trimmed.pack(compress=True)
        if len(candidate) <= max_size:
            return candidate

        return candidate[:max_size]


def peek_question(buf: bytes | bytearray | memoryview) -> tuple[Header, Question | None]:
    """Fast path: unpack only the 12-byte Header and first Question (if QDCOUNT >= 1)."""
    header, pos = Header.unpack(buf, 0)
    if header.qdcount == 0:
        return header, None
    question, _ = Question.unpack(buf, pos)
    return header, question


def rewrite_wire_id(wire: bytes, new_id: int) -> bytes:
    """Return a copy of wire bytes with the 16-bit header ID replaced."""
    if len(wire) < 2:
        return wire
    return struct.pack("!H", new_id & 0xFFFF) + wire[2:]
