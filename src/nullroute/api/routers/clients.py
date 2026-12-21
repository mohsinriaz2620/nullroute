"""Per-client/subnet profile management endpoints."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

import aiosqlite
from fastapi import APIRouter, Depends, HTTPException

from nullroute.api.deps import get_current_session, get_nullroute_app
from nullroute.api.schemas import (
    ClientProfileItem,
    CreateClientProfileRequest,
    DevicePolicyModel,
    UpdateClientProfileRequest,
)
from nullroute.storage import ClientProfileRecord
from nullroute.storage.repo_users import SessionInfo

if TYPE_CHECKING:
    from nullroute.app import NullRouteApp

router = APIRouter(prefix="/api/clients", tags=["clients"])


def _to_item(rec: ClientProfileRecord) -> ClientProfileItem:
    return ClientProfileItem(
        id=rec.id,
        name=rec.name,
        network=rec.network,
        blocking_mode=rec.blocking_mode,
        extra_lists=rec.extra_lists,
        paused_until=rec.paused_until,
        policy=DevicePolicyModel(**rec.policy),
        internet_off=rec.to_matcher_profile().policy.internet_off(),
    )


@router.get("", response_model=list[ClientProfileItem])
async def list_clients(
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> list[ClientProfileItem]:
    rows = await nullroute.clients_repo.list_profiles()
    return [_to_item(r) for r in rows]


@router.post("", response_model=ClientProfileItem, status_code=201)
async def create_client(
    body: CreateClientProfileRequest,
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> ClientProfileItem:
    try:
        rec = await nullroute.clients_repo.add_profile(
            name=body.name,
            network=body.network,
            blocking_mode=body.blocking_mode,
            extra_lists=body.extra_lists,
            policy=body.policy.model_dump(),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except aiosqlite.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Network profile already exists") from exc

    await nullroute.reload_rules_and_profiles()
    return _to_item(rec)


@router.patch("/{profile_id}")
async def update_client(
    profile_id: int,
    body: UpdateClientProfileRequest,
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> dict[str, bool]:
    paused_until = (
        time.time() + body.pause_minutes * 60 if body.pause_minutes is not None else None
    )
    try:
        updated = await nullroute.clients_repo.update_profile(
            profile_id,
            name=body.name,
            network=body.network,
            blocking_mode=body.blocking_mode,
            clear_blocking_mode=body.clear_blocking_mode,
            extra_lists=body.extra_lists,
            paused_until=paused_until,
            clear_pause=body.clear_pause,
            policy=body.policy.model_dump() if body.policy is not None else None,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except aiosqlite.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Network profile already exists") from exc

    if not updated:
        raise HTTPException(status_code=404, detail="Client profile not found")
    await nullroute.reload_rules_and_profiles()
    return {"ok": True}


@router.delete("/{profile_id}")
async def delete_client(
    profile_id: int,
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> dict[str, bool]:
    deleted = await nullroute.clients_repo.delete_profile(profile_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Client profile not found")
    await nullroute.reload_rules_and_profiles()
    return {"ok": True}
