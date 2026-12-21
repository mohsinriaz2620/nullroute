"""Sliding-window heuristics for DNS tunnelling, DGA malware, floods, and filter bypass.

These are heuristics: they raise alerts for a person to review and never block by themselves.
"""

from __future__ import annotations

import math
import re
import time
from collections import Counter, OrderedDict, deque
from dataclasses import dataclass, field, replace

from nullroute.dnswire import Rcode
from nullroute.filtering.categories import CATEGORIES
from nullroute.filtering.suffixset import SuffixSet

WINDOW_SECONDS = 60.0
COOLDOWN_SECONDS = 300.0
MAX_CLIENTS = 2048
MAX_WINDOW_QUERIES = 2000

TUNNEL_UNIQUE_SUBDOMAINS = 20
TUNNEL_MIN_PAYLOAD = 30
TUNNEL_MIN_ENTROPY = 3.3
DGA_UNIQUE_DOMAINS = 10
FLOOD_QUERIES = 1000

_SECOND_LEVEL = {"ac", "co", "com", "edu", "gov", "net", "org", "gob", "mil"}
_CONSONANT_RUN = re.compile(r"[bcdfghjklmnpqrstvwxz]{5,}")
_BYPASS = SuffixSet(CATEGORIES["bypass"].domains)
# Services that legitimately use many long machine-generated hostnames.
_TUNNEL_SAFE = SuffixSet(
    {
        "in-addr.arpa", "ip6.arpa", "cloudfront.net", "amazonaws.com", "akamaiedge.net",
        "akamaihd.net", "googlevideo.com", "googleusercontent.com", "azureedge.net",
        "windows.net", "fbcdn.net", "nflxvideo.net", "local", "lan",
    }
)


@dataclass(slots=True)
class ThreatEvent:
    ts: float
    client_ip: str
    kind: str  # "tunnelling" | "dga" | "flood" | "bypass"
    severity: str  # "high" | "medium" | "low"
    domain: str
    detail: str


@dataclass(slots=True)
class _ClientWindow:
    queries: deque[float] = field(default_factory=lambda: deque(maxlen=MAX_WINDOW_QUERIES))
    payloads: deque[tuple[float, str, str]] = field(
        default_factory=lambda: deque(maxlen=MAX_WINDOW_QUERIES)
    )
    random_nx: deque[tuple[float, str]] = field(
        default_factory=lambda: deque(maxlen=MAX_WINDOW_QUERIES)
    )


def entropy(text: str) -> float:
    """Shannon entropy in bits per character."""
    if not text:
        return 0.0
    size = len(text)
    return -sum((n / size) * math.log2(n / size) for n in Counter(text).values())


def base_domain(qname: str) -> str:
    """Approximate registrable domain without a public suffix list."""
    labels = qname.split(".")
    keep = 3 if len(labels) > 2 and len(labels[-1]) == 2 and labels[-2] in _SECOND_LEVEL else 2
    return ".".join(labels[-keep:])


def looks_random(label: str) -> bool:
    """True for names like 'xkqzvbtrpwmd' that people would not normally register."""
    if len(label) < 10 or label.startswith("xn--") or entropy(label) < 2.8:
        return False
    vowels = sum(c in "aeiou" for c in label) / len(label)
    digits = sum(c.isdigit() for c in label) / len(label)
    return vowels < 0.2 or digits > 0.3 or _CONSONANT_RUN.search(label) is not None


class ThreatDetector:
    def __init__(self) -> None:
        self._clients: OrderedDict[str, _ClientWindow] = OrderedDict()
        self._last_alert: OrderedDict[tuple[str, str, str], float] = OrderedDict()

    def observe(
        self, client_ip: str, qname: str, rcode: int, *, blocked: bool, now: float | None = None
    ) -> list[ThreatEvent]:
        """Update one client's window and return any new alerts."""
        ts = time.time() if now is None else now
        name = qname.rstrip(".").lower()
        win = self._clients.setdefault(client_ip, _ClientWindow())
        self._clients.move_to_end(client_ip)
        if len(self._clients) > MAX_CLIENTS:
            self._clients.popitem(last=False)
        cutoff = ts - WINDOW_SECONDS
        found: list[ThreatEvent] = []

        def alert(kind: str, severity: str, domain: str, detail: str) -> None:
            key = (client_ip, kind, domain)
            last = self._last_alert.get(key)
            if last is not None and ts - last < COOLDOWN_SECONDS:
                return
            self._last_alert[key] = ts
            self._last_alert.move_to_end(key)
            if len(self._last_alert) > MAX_CLIENTS * 4:
                self._last_alert.popitem(last=False)
            found.append(ThreatEvent(ts, client_ip, kind, severity, domain, detail))

        win.queries.append(ts)
        while win.queries and win.queries[0] < cutoff:
            win.queries.popleft()
        if len(win.queries) >= FLOOD_QUERIES:
            alert("flood", "medium", "*", f"{len(win.queries)} DNS queries in 60 seconds")

        # Single-label names are skipped: Chrome sends random ones at startup by design.
        if "." not in name:
            return found

        if (rule := _BYPASS.match(name)) is not None:
            alert("bypass", "low", rule, "Looked up a secure DNS, VPN or proxy service")

        base = base_domain(name)
        payload = name[: -len(base)].replace(".", "")
        if (
            len(payload) >= TUNNEL_MIN_PAYLOAD
            and entropy(payload) >= TUNNEL_MIN_ENTROPY
            and _TUNNEL_SAFE.match(name) is None
        ):
            win.payloads.append((ts, base, payload))
            while win.payloads and win.payloads[0][0] < cutoff:
                win.payloads.popleft()
            unique = {p for _, b, p in win.payloads if b == base}
            if len(unique) >= TUNNEL_UNIQUE_SUBDOMAINS:
                alert(
                    "tunnelling", "high", base,
                    f"{len(unique)} long random subdomains in 60 seconds; data may be hidden in DNS",
                )

        if not blocked and rcode == Rcode.NXDOMAIN and looks_random(base.split(".")[0]):
            win.random_nx.append((ts, base))
            while win.random_nx and win.random_nx[0][0] < cutoff:
                win.random_nx.popleft()
            domains = {d for _, d in win.random_nx}
            if len(domains) >= DGA_UNIQUE_DOMAINS:
                alert(
                    "dga", "high", "*",
                    f"{len(domains)} random non-existent domains in 60 seconds, e.g. {base}",
                )
        return found


def with_client(event: ThreatEvent, client_ip: str) -> ThreatEvent:
    """Copy an event with a privacy-masked client address."""
    return replace(event, client_ip=client_ip)
