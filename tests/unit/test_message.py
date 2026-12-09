"""Unit tests for DNS Message, RDATA types, EDNS(0), truncation, and TTLs."""

from pathlib import Path

from nullroute.dnswire import (
    AAAARecord,
    ARecord,
    Header,
    Message,
    MXRecord,
    NameRecord,
    OptOption,
    OptRecord,
    Question,
    RawRdata,
    Rcode,
    ResourceRecord,
    RRClass,
    RRType,
    SOARecord,
    TXTRecord,
    decrement_ttls,
    max_udp_size,
    min_ttl,
    peek_question,
    rewrite_wire_id,
    set_all_ttls,
)


def test_valid_a_fixture_roundtrip(fixtures_dir: Path) -> None:
    raw = (fixtures_dir / "valid_a.bin").read_bytes()
    msg = Message.unpack(raw)
    assert msg.header.qdcount == 1
    assert msg.questions[0].qname == "example.com"
    assert msg.questions[0].qtype == RRType.A
    repacked = msg.pack()
    reparsed = Message.unpack(repacked)
    assert reparsed.questions == msg.questions


def test_all_rdata_types_roundtrip() -> None:
    query = Message(
        header=Header.build(id=0x0042, rd=1, qdcount=1),
        questions=[Question(qname="example.com", qtype=RRType.A, qclass=RRClass.IN)],
        additionals=[OptRecord(udp_size=1232, flags=0x8000, options=[OptOption(10, b"12345678")]).to_rr()],
    )
    resp = Message.make_response(
        query,
        rcode=Rcode.NOERROR,
        answers=[
            ResourceRecord("example.com", RRType.CNAME, RRClass.IN, 120, NameRecord("alias.example.com")),
            ResourceRecord("alias.example.com", RRType.A, RRClass.IN, 60, ARecord("93.184.216.34")),
            ResourceRecord("alias.example.com", RRType.AAAA, RRClass.IN, 60, AAAARecord("2606:2800:220:1:248:1893:25c8:1946")),
            ResourceRecord("example.com", RRType.MX, RRClass.IN, 300, MXRecord(10, "mail.example.com")),
            ResourceRecord("example.com", RRType.TXT, RRClass.IN, 300, TXTRecord((b"v=spf1 -all", b"second"))),
            ResourceRecord("example.com", 65280, RRClass.IN, 300, RawRdata(b"\xde\xad\xbe\xef")),
        ],
        authorities=[
            ResourceRecord(
                "example.com",
                RRType.SOA,
                RRClass.IN,
                3600,
                SOARecord("ns1.example.com", "hostmaster.example.com", 1, 7200, 900, 1209600, 300),
            )
        ],
    )
    wire = resp.pack()
    decoded = Message.unpack(wire)
    assert len(decoded.answers) == 6
    assert decoded.answers[0].rdata == NameRecord("alias.example.com")
    assert decoded.answers[1].rdata == ARecord("93.184.216.34")
    assert decoded.answers[2].rdata == AAAARecord("2606:2800:220:1:248:1893:25c8:1946")
    assert decoded.answers[3].rdata == MXRecord(10, "mail.example.com")
    assert decoded.answers[4].rdata == TXTRecord((b"v=spf1 -all", b"second"))
    assert decoded.answers[5].rdata == RawRdata(b"\xde\xad\xbe\xef")
    assert isinstance(decoded.authorities[0].rdata, SOARecord)
    assert decoded.authorities[0].rdata.minimum == 300
    assert max_udp_size(decoded) == 1232


def test_peek_question_and_rewrite_id() -> None:
    msg = Message(
        header=Header.build(id=0x1111, qdcount=1),
        questions=[Question("fast.example.org", RRType.AAAA)],
        answers=[ResourceRecord("fast.example.org", RRType.AAAA, RRClass.IN, 60, AAAARecord("::1"))],
    )
    wire = msg.pack()
    hdr, q = peek_question(wire)
    assert hdr.id == 0x1111
    assert q is not None
    assert q.qname == "fast.example.org"
    assert q.qtype == RRType.AAAA

    rewritten = rewrite_wire_id(wire, 0x9999)
    hdr2, _ = peek_question(rewritten)
    assert hdr2.id == 0x9999


def test_truncate_sets_tc_and_respects_limit() -> None:
    q = Question("many.example.com", RRType.A)
    answers = [
        ResourceRecord("many.example.com", RRType.A, RRClass.IN, 300, ARecord(f"192.0.2.{i}"))
        for i in range(40)
    ]
    msg = Message(header=Header.build(id=7, qr=1, qdcount=1), questions=[q], answers=answers)
    truncated = msg.truncate(512)
    assert len(truncated) <= 512
    parsed = Message.unpack(truncated)
    assert parsed.header.tc == 1
    assert len(parsed.answers) < 40


def test_ttl_helpers_skip_opt() -> None:
    opt = OptRecord(udp_size=1232, flags=0x8000).to_rr()
    msg = Message(
        header=Header.build(id=1, qr=1),
        answers=[ResourceRecord("a.test", RRType.A, RRClass.IN, 10, ARecord("1.2.3.4"))],
        additionals=[opt],
    )
    assert min_ttl(msg) == 10
    decrement_ttls(msg, 15, floor=1)
    assert msg.answers[0].ttl == 1
    assert msg.additionals[0].ttl == 0x8000
    set_all_ttls(msg, 300)
    assert msg.answers[0].ttl == 300
    assert msg.additionals[0].ttl == 0x8000
