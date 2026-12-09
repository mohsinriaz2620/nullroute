"""Domain normalization helpers (lower-casing, trailing-dot stripping, IDNA/punycode)."""

from __future__ import annotations

import re

_LABEL_RE = re.compile(r"^[a-z0-9_-]{1,63}$")


def normalize_domain(name: str) -> str | None:
    """Normalize a domain name to lowercase ASCII punycode without trailing dot.

    Returns None if the input is empty, invalid, or exceeds DNS length limits.
    """
    cleaned = name.strip().rstrip(".")
    if not cleaned:
        return None
    if cleaned.startswith("*."):
        cleaned = cleaned[2:]
    if not cleaned:
        return None

    # Fast ASCII path
    if cleaned.isascii():
        lowered = cleaned.lower()
    else:
        try:
            lowered = cleaned.encode("idna").decode("ascii").lower()
        except UnicodeError:
            return None

    if len(lowered) > 253:
        return None

    labels = lowered.split(".")
    for label in labels:
        if not label or len(label) > 63:
            return None
        # Allow underscores for SRV/DMARC/tracker domains like _dmarc or _ad
        if not _LABEL_RE.match(label):
            return None
    return lowered
