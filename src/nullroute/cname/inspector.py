"""CNAME uncloaking inspector (Phase 2 filtering on upstream replies)."""

from __future__ import annotations

from dataclasses import dataclass, field

from nullroute.dnswire import Message, NameRecord, RRType
from nullroute.filtering import FilterEngine


@dataclass(slots=True)
class CnameInspectionResult:
    blocked: bool
    cname_chain: list[str] = field(default_factory=list)
    matched_rule: str | None = None
    matched_target: str | None = None
    list_id: int | None = None


def extract_cname_chain(msg: Message) -> list[str]:
    """Return all CNAME target names appearing in the Answer section in order."""
    chain: list[str] = []
    for rr in msg.answers:
        if rr.rtype == RRType.CNAME and isinstance(rr.rdata, NameRecord):
            chain.append(rr.rdata.target)
    return chain


def inspect_cnames(
    msg: Message,
    engine: FilterEngine,
    *,
    allowlisted: bool = False,
    extra_list_ids: tuple[int, ...] = (),
) -> CnameInspectionResult:
    """Inspect every intermediate and final CNAME target in msg.

    If the original queried name was explicitly allowlisted (allowlist provenance),
    CNAME blocking is skipped while still recording the observed CNAME chain.
    """
    chain = extract_cname_chain(msg)
    if not chain or allowlisted:
        return CnameInspectionResult(blocked=False, cname_chain=chain)

    for target in chain:
        verdict = engine.check(target, extra_list_ids=extra_list_ids)
        if verdict.blocked:
            return CnameInspectionResult(
                blocked=True,
                cname_chain=chain,
                matched_rule=verdict.matched_rule,
                matched_target=target,
                list_id=verdict.list_id,
            )

    return CnameInspectionResult(blocked=False, cname_chain=chain)
