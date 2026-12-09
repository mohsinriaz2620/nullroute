"""Unit tests for Sinkhole response synthesizer."""

from nullroute.dnswire import AAAARecord, ARecord, Header, Message, Question, Rcode, RRType
from nullroute.sinkhole import BlockingMode, synthesize_blocked_reply


def _query(qname: str, qtype: RRType) -> Message:
    return Message(
        header=Header.build(id=0x4455, rd=1, qdcount=1),
        questions=[Question(qname=qname, qtype=qtype)],
    )


def test_sinkhole_null_mode() -> None:
    a_reply = synthesize_blocked_reply(_query("ads.test", RRType.A), mode=BlockingMode.NULL, ttl=300)
    assert a_reply.header.rcode == Rcode.NOERROR
    assert len(a_reply.answers) == 1
    assert a_reply.answers[0].rdata == ARecord("0.0.0.0")
    assert a_reply.answers[0].ttl == 300

    aaaa_reply = synthesize_blocked_reply(_query("ads.test", RRType.AAAA), mode=BlockingMode.NULL, ttl=300)
    assert aaaa_reply.header.rcode == Rcode.NOERROR
    assert aaaa_reply.answers[0].rdata == AAAARecord("::")

    https_reply = synthesize_blocked_reply(_query("ads.test", RRType.HTTPS), mode=BlockingMode.NULL)
    assert https_reply.header.rcode == Rcode.NOERROR
    assert https_reply.answers == []


def test_sinkhole_nxdomain_refused_nodata_custom() -> None:
    nx = synthesize_blocked_reply(_query("ads.test", RRType.A), mode=BlockingMode.NXDOMAIN)
    assert nx.header.rcode == Rcode.NXDOMAIN
    assert nx.answers == []

    ref = synthesize_blocked_reply(_query("ads.test", RRType.A), mode=BlockingMode.REFUSED)
    assert ref.header.rcode == Rcode.REFUSED

    nodata = synthesize_blocked_reply(_query("ads.test", RRType.A), mode=BlockingMode.NODATA)
    assert nodata.header.rcode == Rcode.NOERROR
    assert nodata.answers == []

    custom = synthesize_blocked_reply(
        _query("ads.test", RRType.A),
        mode=BlockingMode.CUSTOM,
        custom_ipv4="192.0.2.99",
        ttl=60,
    )
    assert custom.answers[0].rdata == ARecord("192.0.2.99")
    assert custom.answers[0].ttl == 60
