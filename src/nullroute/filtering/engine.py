"""Four-stage domain filtering engine with atomic snapshot swapping."""

from __future__ import annotations

from dataclasses import dataclass

from nullroute.filtering.exactset import ExactSet
from nullroute.filtering.normalize import normalize_domain
from nullroute.filtering.regexset import RegexSet
from nullroute.filtering.snapshot import FilterSnapshot, SnapshotCounts
from nullroute.filtering.suffixset import SuffixSet


@dataclass(frozen=True, slots=True)
class FilterVerdict:
    blocked: bool
    allowlisted: bool = False
    stage: str = "default"
    matched_rule: str | None = None
    list_id: int | None = None


class FilterEngine:
    """Evaluates queries in fixed precedence:
    1. allowlist (exact, then suffix)
    2. exact denylist
    3. suffix denylist
    4. regex denylist
    """

    def __init__(self, snapshot: FilterSnapshot | None = None) -> None:
        self.snapshot: FilterSnapshot = snapshot or FilterSnapshot.empty()

    def swap(self, snapshot: FilterSnapshot) -> None:
        """Atomically replace the active snapshot under the GIL."""
        self.snapshot = snapshot

    def check(self, qname: str, *, extra_list_ids: tuple[int, ...] = ()) -> FilterVerdict:
        norm = normalize_domain(qname)
        if norm is None:
            return FilterVerdict(blocked=False, stage="invalid")

        snap = self.snapshot

        # 1. Allowlist overrides everything
        rule = snap.allow_exact.match(norm)
        if rule is not None:
            return FilterVerdict(
                blocked=False,
                allowlisted=True,
                stage="allow_exact",
                matched_rule=rule,
            )

        rule = snap.allow_suffix.match(norm)
        if rule is not None:
            return FilterVerdict(
                blocked=False,
                allowlisted=True,
                stage="allow_suffix",
                matched_rule=rule,
            )

        # 2. Exact denylist
        rule = snap.deny_exact.match(norm)
        if rule is not None:
            list_id = snap.domain_list_ids.get(rule) if snap.domain_list_ids else None
            return FilterVerdict(
                blocked=True,
                allowlisted=False,
                stage="deny_exact",
                matched_rule=rule,
                list_id=list_id,
            )

        # 3. Suffix denylist
        rule = snap.deny_suffix.match(norm)
        if rule is not None:
            list_id = snap.domain_list_ids.get(rule) if snap.domain_list_ids else None
            return FilterVerdict(
                blocked=True,
                allowlisted=False,
                stage="deny_suffix",
                matched_rule=rule,
                list_id=list_id,
            )

        # 4. Regex denylist
        rule = snap.regexes.match(norm)
        if rule is not None:
            return FilterVerdict(
                blocked=True,
                allowlisted=False,
                stage="regex",
                matched_rule=rule,
            )

        # 5. Optional per-client extra blocklists
        if extra_list_ids and snap.extra_list_sets:
            for lid in extra_list_ids:
                extra_set = snap.extra_list_sets.get(lid)
                if extra_set is not None:
                    rule = extra_set.match(norm)
                    if rule is not None:
                        return FilterVerdict(
                            blocked=True,
                            allowlisted=False,
                            stage="profile_extra_list",
                            matched_rule=rule,
                            list_id=lid,
                        )

        return FilterVerdict(blocked=False, allowlisted=False, stage="default")


def build_snapshot(
    *,
    allow_exact: set[str] | None = None,
    allow_suffix: set[str] | None = None,
    deny_exact: set[str] | None = None,
    deny_suffix: set[str] | None = None,
    regex_patterns: list[str] | None = None,
    domain_list_ids: dict[str, int] | None = None,
    extra_list_sets: dict[int, SuffixSet] | None = None,
) -> FilterSnapshot:
    """Compile normalized domain sets and regexes into an immutable FilterSnapshot."""
    ae = ExactSet(allow_exact or ())
    asuf = SuffixSet(allow_suffix or ())
    de = ExactSet(deny_exact or ())
    dsuf = SuffixSet(deny_suffix or ())
    rx = RegexSet(regex_patterns or ())
    counts = SnapshotCounts(
        allow_exact=len(ae),
        allow_suffix=len(asuf),
        deny_exact=len(de),
        deny_suffix=len(dsuf),
        regex=len(rx),
    )
    return FilterSnapshot(
        allow_exact=ae,
        allow_suffix=asuf,
        deny_exact=de,
        deny_suffix=dsuf,
        regexes=rx,
        counts=counts,
        domain_list_ids=domain_list_ids,
        extra_list_sets=extra_list_sets,
    )
