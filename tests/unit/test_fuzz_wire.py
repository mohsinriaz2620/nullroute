"""Hypothesis property-based fuzz tests for the RFC 1035 wire parser."""

from hypothesis import given, settings
from hypothesis import strategies as st

from nullroute.dnswire import Message, WireError, peek_question


@given(data=st.binary(min_size=0, max_size=1024))
@settings(max_examples=500)
def test_fuzz_message_unpack_never_crashes(data: bytes) -> None:
    """Arbitrary bytes must either unpack cleanly or raise WireError—never crash/hang."""
    try:
        msg = Message.unpack(data)
    except WireError:
        return

    repacked = msg.pack(compress=True)
    reparsed = Message.unpack(repacked)
    assert reparsed.header.id == msg.header.id
    assert len(reparsed.questions) == len(msg.questions)
    assert len(reparsed.answers) == len(msg.answers)


@given(data=st.binary(min_size=0, max_size=512))
@settings(max_examples=300)
def test_fuzz_peek_question_never_crashes(data: bytes) -> None:
    """Fast-path peek_question must only return (Header, Question|None) or raise WireError."""
    try:
        hdr, q = peek_question(data)
    except WireError:
        return
    assert 0 <= hdr.id <= 0xFFFF
    if hdr.qdcount == 0:
        assert q is None
    else:
        assert q is not None
