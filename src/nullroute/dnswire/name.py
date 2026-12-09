"""RFC 1035 §3.1 / §4.1.4 DNS domain name decoding and compression-aware encoding."""

from __future__ import annotations

from nullroute.dnswire.constants import MAX_COMPRESSION_HOPS, MAX_LABEL_LEN, MAX_NAME_WIRE_LEN
from nullroute.dnswire.errors import (
    LabelTooLong,
    NameTooLong,
    PointerLoop,
    PointerOutOfRange,
    ReservedLabelType,
    ShortBuffer,
)


def _decode_label(raw_label: bytes | bytearray | memoryview) -> str:
    """Decode raw label octets to a safe printable string."""
    # RFC 1035 labels are opaque octets, usually ASCII hostnames.
    # Escape non-printable or dot bytes if encountered in fuzz/arbitrary payloads,
    # while keeping normal ASCII names verbatim.
    b = bytes(raw_label)
    try:
        text = b.decode("ascii")
        if all(33 <= ord(ch) <= 126 and ch not in (".", "\\") for ch in text):
            return text
    except UnicodeDecodeError:
        pass
    out: list[str] = []
    for byte in b:
        if 33 <= byte <= 126 and byte != ord(".") and byte != ord("\\"):
            out.append(chr(byte))
        else:
            out.append(f"\\{byte:03d}")
    return "".join(out)


def _encode_label(label: str) -> bytes:
    """Encode a printable label string back to raw octets (supports \\DDD escapes)."""
    if "\\" not in label:
        raw = label.encode("ascii")
    else:
        buf = bytearray()
        i = 0
        n = len(label)
        while i < n:
            if label[i] == "\\" and i + 3 < n and label[i + 1 : i + 4].isdigit():
                val = int(label[i + 1 : i + 4])
                if val > 255:
                    raise LabelTooLong(f"Invalid escaped octet \\{val:03d}")
                buf.append(val)
                i += 4
            else:
                buf.append(ord(label[i]) & 0xFF)
                i += 1
        raw = bytes(buf)
    if len(raw) == 0:
        raise LabelTooLong("Empty non-root DNS label")
    if len(raw) > MAX_LABEL_LEN:
        raise LabelTooLong(f"Label length {len(raw)} exceeds {MAX_LABEL_LEN}")
    return raw


def read_name(buf: bytes | bytearray | memoryview, offset: int) -> tuple[str, int]:
    """Decode a DNS domain name from buf starting at offset.

    Supports RFC 1035 §4.1.4 compression pointers while enforcing:
    - pointer target bounds (0 <= ptr < len(buf))
    - hop limit <= 16 and visited-offset loop detection
    - 255-octet decoded wire-format ceiling
    - rejection of reserved label prefixes (01xxxxxx / 10xxxxxx)
    """
    buf_len = len(buf)
    if offset < 0 or offset >= buf_len:
        raise ShortBuffer(f"Offset {offset} out of bounds for buffer of length {buf_len}")

    pos = offset
    return_pos: int | None = None
    labels: list[str] = []
    wire_len = 0
    hops = 0
    visited: set[int] = set()

    while True:
        if pos >= buf_len:
            raise ShortBuffer(f"Unexpected end of buffer reading name at offset {pos}")

        length_byte = buf[pos]
        tag = length_byte & 0xC0

        if tag == 0xC0:
            # Compression pointer: 2 octets
            if pos + 1 >= buf_len:
                raise ShortBuffer(f"Truncated compression pointer at offset {pos}")
            ptr = ((length_byte & 0x3F) << 8) | buf[pos + 1]
            if ptr >= buf_len:
                raise PointerOutOfRange(f"Compression pointer {ptr} >= buffer length {buf_len}")
            if return_pos is None:
                return_pos = pos + 2
            hops += 1
            if hops > MAX_COMPRESSION_HOPS or ptr in visited:
                raise PointerLoop(f"Compression pointer loop or hop limit exceeded at {ptr}")
            visited.add(ptr)
            pos = ptr
            continue

        if tag in (0x40, 0x80):
            raise ReservedLabelType(
                f"Reserved label prefix 0x{length_byte:02x} at offset {pos}"
            )

        # Standard label (tag == 0x00)
        label_len = length_byte
        if label_len == 0:
            wire_len += 1
            if wire_len > MAX_NAME_WIRE_LEN:
                raise NameTooLong(f"Decoded wire name length {wire_len} exceeds {MAX_NAME_WIRE_LEN}")
            if return_pos is None:
                return_pos = pos + 1
            break

        if label_len > MAX_LABEL_LEN:
            raise LabelTooLong(f"Label length {label_len} exceeds {MAX_LABEL_LEN}")

        if pos + 1 + label_len > buf_len:
            raise ShortBuffer(
                f"Label of length {label_len} at {pos + 1} exceeds buffer length {buf_len}"
            )

        wire_len += 1 + label_len
        # Must leave room for at least the 1-byte root terminator
        if wire_len >= MAX_NAME_WIRE_LEN:
            raise NameTooLong(f"Decoded wire name length {wire_len + 1} exceeds {MAX_NAME_WIRE_LEN}")

        labels.append(_decode_label(buf[pos + 1 : pos + 1 + label_len]))
        pos += 1 + label_len

    name = "." if not labels else ".".join(labels)
    return name, return_pos


def write_name(
    buf: bytearray,
    name: str,
    compression: dict[str, int] | None = None,
) -> None:
    """Encode a domain name into buf with optional RFC 1035 suffix compression."""
    cleaned = name.strip()
    if cleaned in ("", "."):
        buf.append(0)
        return

    if cleaned.endswith("."):
        cleaned = cleaned[:-1]

    parts = cleaned.split(".")
    encoded_labels = [_encode_label(part) for part in parts]

    # Verify total uncompressed wire length ceiling (<= 255)
    total_wire = sum(1 + len(lbl) for lbl in encoded_labels) + 1
    if total_wire > MAX_NAME_WIRE_LEN:
        raise NameTooLong(f"Encoded wire name length {total_wire} exceeds {MAX_NAME_WIRE_LEN}")

    lower_parts = [part.lower() for part in parts]

    for idx, raw_lbl in enumerate(encoded_labels):
        suffix_key = ".".join(lower_parts[idx:])
        if compression is not None and suffix_key in compression:
            ptr = compression[suffix_key]
            if ptr < 0x4000:
                buf.append(0xC0 | ((ptr >> 8) & 0x3F))
                buf.append(ptr & 0xFF)
                return

        if compression is not None and len(buf) < 0x4000:
            compression[suffix_key] = len(buf)

        buf.append(len(raw_lbl))
        buf.extend(raw_lbl)

    buf.append(0)


def equal_names(a: str, b: str) -> bool:
    """Case-insensitive RFC 1035 §2.3.3 domain name comparison."""
    na = a.rstrip(".").lower()
    nb = b.rstrip(".").lower()
    return na == nb
