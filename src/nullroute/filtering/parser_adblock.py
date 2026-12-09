"""Adblock-style DNS blocklist parser (||domain^ and @@||domain^)."""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator

from nullroute.filtering.normalize import normalize_domain

# Matches @@||domain^ or ||domain^ with optional DNS-compatible modifiers ($important, etc.)
_ADBLOCK_RE = re.compile(r"^(@@)?\|\|([a-zA-Z0-9._-]+)\^(?:\$(.*))?$")


def parse_adblock(lines: Iterable[str]) -> Iterator[tuple[str, bool]]:
    """Yield (normalized_domain, is_allow) from Adblock-style filter lines.

    Ignores comments, cosmetic rules, path rules, and unsupported wildcards.
    """
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith(("!", "[")) or "##" in line or "#@#" in line:
            continue
        m = _ADBLOCK_RE.match(line)
        if m is None:
            continue
        is_allow = m.group(1) == "@@"
        domain = normalize_domain(m.group(2))
        if domain is not None:
            yield domain, is_allow
