"""Immutable FilterSnapshot bundle swapped atomically by FilterEngine."""

from __future__ import annotations

from dataclasses import dataclass

from nullroute.filtering.exactset import ExactSet
from nullroute.filtering.regexset import RegexSet
from nullroute.filtering.suffixset import SuffixSet


@dataclass(frozen=True, slots=True)
class SnapshotCounts:
    allow_exact: int = 0
    allow_suffix: int = 0
    deny_exact: int = 0
    deny_suffix: int = 0
    regex: int = 0

    @property
    def total(self) -> int:
        return (
            self.allow_exact
            + self.allow_suffix
            + self.deny_exact
            + self.deny_suffix
            + self.regex
        )


@dataclass(frozen=True, slots=True)
class FilterSnapshot:
    """Immutable compiled rule snapshot for lock-free reads."""

    allow_exact: ExactSet
    allow_suffix: SuffixSet
    deny_exact: ExactSet
    deny_suffix: SuffixSet
    regexes: RegexSet
    counts: SnapshotCounts
    domain_list_ids: dict[str, int] | None = None
    extra_list_sets: dict[int, SuffixSet] | None = None

    @classmethod
    def empty(cls) -> FilterSnapshot:
        return cls(
            allow_exact=ExactSet(),
            allow_suffix=SuffixSet(),
            deny_exact=ExactSet(),
            deny_suffix=SuffixSet(),
            regexes=RegexSet(),
            counts=SnapshotCounts(),
        )
