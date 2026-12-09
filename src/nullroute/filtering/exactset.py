"""O(1) exact domain set matcher."""

from __future__ import annotations

from collections.abc import Iterable


class ExactSet:
    """Immutable hash-set for O(1) exact domain lookups."""

    __slots__ = ("_domains",)

    def __init__(self, domains: Iterable[str] = ()) -> None:
        self._domains: frozenset[str] = frozenset(domains)

    def match(self, qname: str) -> str | None:
        return qname if qname in self._domains else None

    def __len__(self) -> int:
        return len(self._domains)

    def __contains__(self, qname: str) -> bool:
        return qname in self._domains
