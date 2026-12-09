"""Educational reversed-label trie for domain suffix matching and benchmarks."""

from __future__ import annotations

from collections.abc import Iterable


class _TrieNode:
    __slots__ = ("children", "terminal")

    def __init__(self) -> None:
        self.children: dict[str, _TrieNode] = {}
        self.terminal: bool = False


class ReversedLabelTrie:
    """Reversed-label trie matching com -> example -> ads semantics.

    Kept for educational comparison and benchmarks against SuffixSet.
    """

    __slots__ = ("_root", "_count")

    def __init__(self, domains: Iterable[str] = ()) -> None:
        self._root = _TrieNode()
        self._count = 0
        for domain in domains:
            self.insert(domain)

    def insert(self, domain: str) -> None:
        if not domain:
            return
        node = self._root
        for label in reversed(domain.split(".")):
            child = node.children.get(label)
            if child is None:
                child = _TrieNode()
                node.children[label] = child
            node = child
        if not node.terminal:
            node.terminal = True
            self._count += 1

    def match(self, qname: str) -> str | None:
        if not qname:
            return None
        labels = qname.split(".")
        node = self._root
        matched_parts: list[str] = []
        for label in reversed(labels):
            child = node.children.get(label)
            if child is None:
                return None
            matched_parts.append(label)
            node = child
            if node.terminal:
                return ".".join(reversed(matched_parts))
        return None

    def __len__(self) -> int:
        return self._count

    def __contains__(self, qname: str) -> bool:
        return self.match(qname) is not None
