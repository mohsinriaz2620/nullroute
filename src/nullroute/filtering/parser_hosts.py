"""Hosts-file blocklist parser (0.0.0.0 / 127.0.0.1 domain lines)."""

from __future__ import annotations

from collections.abc import Iterable, Iterator

from nullroute.filtering.normalize import normalize_domain

_SKIP_NAMES = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "local",
        "broadcasthost",
        "ip6-localhost",
        "ip6-loopback",
        "ip6-localnet",
        "ip6-mcastprefix",
        "ip6-allnodes",
        "ip6-allrouters",
        "ip6-allhosts",
        "0.0.0.0",
    }
)
_SINK_IPS = frozenset({"0.0.0.0", "127.0.0.1", "::", "::1"})


def parse_hosts(lines: Iterable[str]) -> Iterator[str]:
    """Yield normalized blocked domains from a hosts-format iterable."""
    for raw_line in lines:
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) == 1:
            # Bare domain list fallback
            candidate = parts[0]
        elif parts[0] in _SINK_IPS:
            candidate = parts[1]
        else:
            continue

        norm = normalize_domain(candidate)
        if norm is not None and norm not in _SKIP_NAMES:
            yield norm
