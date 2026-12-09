"""O(labels) suffix-walk domain set matcher (production wildcard-subdomain matcher)."""

from __future__ import annotations

from collections.abc import Iterable


class SuffixSet:
    """Hash-set checked by walking up domain labels (a.b.example.com -> b.example.com -> example.com).

    Provides exact + subdomain wildcard semantics in O(labels) with much lower
    RAM overhead than a dict-based trie in Python.
    """

    __slots__ = ("_domains",)

    def __init__(self, domains: Iterable[str] = ()) -> None:
        self._domains: frozenset[str] = frozenset(domains)

    def match(self, qname: str) -> str | None:
        """Return the matching suffix rule if qname or any parent domain is in the set."""
        domains = self._domains
        if not domains or not qname:
            return None

        if qname in domains:
            return qname

        idx = qname.find(".")
        while idx != -1:
            parent = qname[idx + 1 :]
            if parent in domains:
                return parent
            idx = qname.find(".", idx + 1)
        return None

    def __len__(self) -> int:
        return len(self._domains)

    def __contains__(self, qname: str) -> bool:
        return self.match(qname) is not None
