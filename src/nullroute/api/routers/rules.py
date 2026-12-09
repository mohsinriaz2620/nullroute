"""Allow, deny, and regex rule management endpoints plus live rule tester."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal, cast

import aiosqlite
from fastapi import APIRouter, Depends, HTTPException, Query

from nullroute.api.deps import get_current_session, get_nullroute_app
from nullroute.api.schemas import (
    CreateRuleRequest,
    RuleItem,
    TestRuleRequest,
    TestRuleResponse,
)
from nullroute.filtering import UnsafeRegexError
from nullroute.storage.repo_users import SessionInfo

if TYPE_CHECKING:
    from nullroute.app import NullRouteApp

router = APIRouter(prefix="/api/rules", tags=["rules"])


@router.get("", response_model=list[RuleItem])
async def list_rules(
    kind: Literal["allow", "deny", "regex"] | None = Query(default=None),
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> list[RuleItem]:
    rows = await nullroute.rules_repo.list_rules(kind=kind)
    return [
        RuleItem(
            id=r.id,
            kind=cast(Literal["allow", "deny", "regex"], r.kind),
            match_type=cast(Literal["exact", "suffix", "regex"], r.match_type),
            value=r.value,
            comment=r.comment,
            enabled=r.enabled,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("", response_model=RuleItem, status_code=201)
async def create_rule(
    body: CreateRuleRequest,
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> RuleItem:
    try:
        rec = await nullroute.rules_repo.add_rule(
            kind=body.kind,
            value=body.value,
            match_type=body.match_type,
            comment=body.comment,
        )
    except (ValueError, UnsafeRegexError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except aiosqlite.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Rule already exists") from exc

    await nullroute.reload_rules_and_profiles()
    return RuleItem(
        id=rec.id,
        kind=cast(Literal["allow", "deny", "regex"], rec.kind),
        match_type=cast(Literal["exact", "suffix", "regex"], rec.match_type),
        value=rec.value,
        comment=rec.comment,
        enabled=rec.enabled,
        created_at=rec.created_at,
    )


@router.delete("/{rule_id}")
async def delete_rule(
    rule_id: int,
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> dict[str, bool]:
    deleted = await nullroute.rules_repo.delete_rule(rule_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Rule not found")
    await nullroute.reload_rules_and_profiles()
    return {"ok": True}


@router.post("/test", response_model=TestRuleResponse)
async def test_rule(
    body: TestRuleRequest,
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> TestRuleResponse:
    verdict = nullroute.filter_engine.check(body.domain)
    return TestRuleResponse(
        domain=body.domain,
        blocked=verdict.blocked,
        allowlisted=verdict.allowlisted,
        stage=verdict.stage,
        matched_rule=verdict.matched_rule,
    )
