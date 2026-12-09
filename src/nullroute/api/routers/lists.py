"""Blocklist subscription CRUD and manual Sync Now endpoint."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal, cast

import aiosqlite
from fastapi import APIRouter, Depends, HTTPException

from nullroute.api.deps import get_current_session, get_nullroute_app
from nullroute.api.schemas import (
    BlocklistItem,
    CreateBlocklistRequest,
    SyncListsResponse,
    UpdateBlocklistRequest,
)
from nullroute.storage.repo_users import SessionInfo

if TYPE_CHECKING:
    from nullroute.app import NullRouteApp

router = APIRouter(prefix="/api/lists", tags=["lists"])


@router.get("", response_model=list[BlocklistItem])
async def list_blocklists(
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> list[BlocklistItem]:
    rows = await nullroute.lists_repo.list_sources()
    return [
        BlocklistItem(
            id=r.id,
            name=r.name,
            url=r.url,
            fmt=cast(Literal["hosts", "adblock"], r.fmt if r.fmt in ("hosts", "adblock") else "hosts"),
            enabled=r.enabled,
            domain_count=r.domain_count,
            last_synced_at=r.last_synced_at,
            last_error=r.last_error,
        )
        for r in rows
    ]


@router.post("", response_model=BlocklistItem, status_code=201)
async def create_blocklist(
    body: CreateBlocklistRequest,
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> BlocklistItem:
    try:
        rec = await nullroute.lists_repo.add_source(
            name=body.name, url=body.url, fmt=body.fmt, enabled=body.enabled
        )
    except aiosqlite.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Blocklist URL already subscribed") from exc
    return BlocklistItem(
        id=rec.id,
        name=rec.name,
        url=rec.url,
        fmt=cast(Literal["hosts", "adblock"], rec.fmt),
        enabled=rec.enabled,
        domain_count=rec.domain_count,
        last_synced_at=rec.last_synced_at,
        last_error=rec.last_error,
    )


@router.patch("/{list_id}")
async def update_blocklist(
    list_id: int,
    body: UpdateBlocklistRequest,
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> dict[str, bool]:
    updated = await nullroute.lists_repo.update_source(list_id, enabled=body.enabled, name=body.name)
    if not updated:
        raise HTTPException(status_code=404, detail="Blocklist not found")
    await nullroute.reload_rules_and_profiles()
    return {"ok": True}


@router.delete("/{list_id}")
async def delete_blocklist(
    list_id: int,
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> dict[str, bool]:
    deleted = await nullroute.lists_repo.delete_source(list_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Blocklist not found")
    await nullroute.reload_rules_and_profiles()
    return {"ok": True}


@router.post("/sync", response_model=SyncListsResponse)
async def sync_blocklists(
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> SyncListsResponse:
    sources = await nullroute.lists_repo.list_sources()
    synced = 0
    failed = 0
    for rec in sources:
        if not rec.enabled:
            continue
        res = await nullroute.blocklist_loader.download_source(rec.to_loader_source())
        if res.success:
            synced += 1
            await nullroute.lists_repo.update_sync_state(
                rec.id, etag=res.etag, last_modified=res.last_modified, last_error=None
            )
        else:
            failed += 1
            await nullroute.lists_repo.update_sync_state(rec.id, last_error=res.error)

    await nullroute.reload_rules_and_profiles()
    return SyncListsResponse(
        synced=synced,
        failed=failed,
        total_rules=nullroute.filter_engine.snapshot.counts.total,
    )
