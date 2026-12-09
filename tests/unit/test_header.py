"""Unit tests for DNS 12-byte Header packing and unpacking."""

import pytest

from nullroute.dnswire import Header, Opcode, Rcode, ShortBuffer, make_formerr_reply


def test_header_roundtrip() -> None:
    hdr = Header.build(
        id=0x1234,
        qr=1,
        opcode=Opcode.QUERY,
        aa=1,
        tc=0,
        rd=1,
        ra=1,
        z=0,
        ad=1,
        cd=0,
        rcode=Rcode.NXDOMAIN,
        qdcount=1,
        ancount=0,
        nscount=1,
        arcount=1,
    )
    raw = hdr.pack()
    assert len(raw) == 12
    unpacked, next_pos = Header.unpack(raw)
    assert next_pos == 12
    assert unpacked.id == 0x1234
    assert unpacked.qr == 1
    assert unpacked.opcode == Opcode.QUERY
    assert unpacked.aa == 1
    assert unpacked.tc == 0
    assert unpacked.rd == 1
    assert unpacked.ra == 1
    assert unpacked.ad == 1
    assert unpacked.cd == 0
    assert unpacked.rcode == Rcode.NXDOMAIN
    assert unpacked.qdcount == 1
    assert unpacked.nscount == 1
    assert unpacked.arcount == 1


def test_header_flag_setters() -> None:
    hdr = Header.build(id=0xABCD)
    hdr.qr = 1
    hdr.tc = 1
    hdr.rcode = Rcode.REFUSED
    assert hdr.qr == 1
    assert hdr.tc == 1
    assert hdr.rcode == Rcode.REFUSED


def test_header_short_buffer() -> None:
    with pytest.raises(ShortBuffer):
        Header.unpack(b"\x00" * 11)


def test_make_formerr_reply() -> None:
    assert make_formerr_reply(b"\x01\x02") is None
    query_hdr = Header.build(id=0xCAFE, qr=0, rd=1, qdcount=1).pack()
    reply_raw = make_formerr_reply(query_hdr)
    assert reply_raw is not None
    reply, _ = Header.unpack(reply_raw)
    assert reply.id == 0xCAFE
    assert reply.qr == 1
    assert reply.rd == 1
    assert reply.rcode == Rcode.FORMERR
    assert reply.qdcount == 0
