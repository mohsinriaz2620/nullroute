"""Unit tests for RFC 1035 DNS name decoding, compression pointers, and bounds checks."""

from pathlib import Path

import pytest

from nullroute.dnswire import (
    LabelTooLong,
    NameTooLong,
    PointerLoop,
    PointerOutOfRange,
    ReservedLabelType,
    ShortBuffer,
    equal_names,
    read_name,
    write_name,
)


def test_read_write_standard_name() -> None:
    buf = bytearray()
    comp: dict[str, int] = {}
    write_name(buf, "www.example.com", comp)
    name, pos = read_name(buf, 0)
    assert name == "www.example.com"
    assert pos == len(buf)


def test_root_name() -> None:
    buf = bytearray()
    write_name(buf, ".")
    assert buf == b"\x00"
    name, pos = read_name(buf, 0)
    assert name == "."
    assert pos == 1


def test_suffix_compression_case_insensitive() -> None:
    buf = bytearray()
    comp: dict[str, int] = {}
    write_name(buf, "a.Example.COM", comp)
    off2 = len(buf)
    write_name(buf, "b.example.com", comp)
    assert len(buf) < off2 + len(b"\x01b\x07example\x03com\x00")
    n1, p1 = read_name(buf, 0)
    n2, p2 = read_name(buf, off2)
    assert n1 == "a.Example.COM"
    assert n2 == "b.Example.COM"
    assert equal_names(n1, "a.example.com")
    assert p1 == off2
    assert p2 == len(buf)


def test_self_referential_pointer_loop_0xc0_0x0c() -> None:
    # 12-byte dummy header + pointer at offset 12 pointing back to offset 12 (0xC0 0x0C)
    packet = b"\x00" * 12 + b"\xc0\x0c"
    with pytest.raises(PointerLoop):
        read_name(packet, 12)


def test_chained_pointers_fixture(fixtures_dir: Path) -> None:
    data = (fixtures_dir / "chained_pointers.bin").read_bytes()
    # Query has chained pointers at end of packet
    name, next_pos = read_name(data, 12)
    assert name == "example.com"
    second_name, end_pos = read_name(data, next_pos)
    assert second_name == "sub.example.com"
    assert end_pos == len(data)


def test_pointer_loop_fixture(fixtures_dir: Path) -> None:
    data = (fixtures_dir / "pointer_loop.bin").read_bytes()
    with pytest.raises(PointerLoop):
        read_name(data, 12)


def test_long_label_fixture(fixtures_dir: Path) -> None:
    data = (fixtures_dir / "long_label.bin").read_bytes()
    # 0x40..0x7F is reserved label type (01xxxxxx), 0x80..0xBF is 10xxxxxx
    with pytest.raises((ReservedLabelType, LabelTooLong)):
        read_name(data, 12)


def test_hop_limit_16() -> None:
    # Build 17 chained pointers + root label -> exceeds 16 hops
    buf = bytearray()
    for i in range(17):
        target = (i + 1) * 2
        buf.extend(bytes([0xC0 | ((target >> 8) & 0x3F), target & 0xFF]))
    buf.append(0)
    with pytest.raises(PointerLoop):
        read_name(buf, 0)

    # Exactly 16 hops should succeed
    buf16 = bytearray()
    for i in range(16):
        target = (i + 1) * 2
        buf16.extend(bytes([0xC0 | ((target >> 8) & 0x3F), target & 0xFF]))
    buf16.extend(b"\x01a\x00")
    name, pos = read_name(buf16, 0)
    assert name == "a"
    assert pos == 2


def test_pointer_out_of_range() -> None:
    buf = b"\xc0\xff"
    with pytest.raises(PointerOutOfRange):
        read_name(buf, 0)


def test_reserved_label_types() -> None:
    with pytest.raises(ReservedLabelType):
        read_name(b"\x41a\x00", 0)
    with pytest.raises(ReservedLabelType):
        read_name(b"\x81a\x00", 0)


def test_name_too_long_255_ceiling() -> None:
    # 4 labels of 62 octets -> 4*(1+62) + 1 = 253 <= 255 (valid)
    valid = ("a" * 62 + ".") * 3 + "a" * 62
    buf = bytearray()
    write_name(buf, valid)
    assert len(buf) == 253
    decoded, _ = read_name(buf, 0)
    assert equal_names(decoded, valid)

    # 4 labels of 63 octets -> 4*(1+63) + 1 = 257 > 255 (invalid)
    too_long = ("a" * 63 + ".") * 3 + "a" * 63
    with pytest.raises(NameTooLong):
        write_name(bytearray(), too_long)

    raw_too_long = (b"\x3f" + b"a" * 63) * 4 + b"\x00"
    with pytest.raises(NameTooLong):
        read_name(raw_too_long, 0)


def test_write_label_too_long() -> None:
    with pytest.raises(LabelTooLong):
        write_name(bytearray(), "a" * 64 + ".com")


def test_short_buffer_in_label() -> None:
    with pytest.raises(ShortBuffer):
        read_name(b"\x05abc", 0)
