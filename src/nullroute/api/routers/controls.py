"""Device discovery, one-click categories, and threat alerts."""

from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends

from nullroute.api.deps import get_current_session, get_nullroute_app
from nullroute.api.schemas import CategoryItem, DeviceItem, ThreatItem, UpdateCategoriesRequest
from nullroute.filtering.categories import CATEGORIES
from nullroute.storage.repo_users import SessionInfo

if TYPE_CHECKING:
    from nullroute.app import NullRouteApp

router = APIRouter(prefix="/api", tags=["controls"])


@router.get("/devices", response_model=list[DeviceItem])
async def list_devices(
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> list[DeviceItem]:
    rows = await nullroute.logs_repo.seen_devices()
    return [DeviceItem(**r, name=nullroute.device_name(r["ip"])) for r in rows]


@router.get("/categories", response_model=list[CategoryItem])
async def list_categories(
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> list[CategoryItem]:
    enabled = set(await nullroute.blocked_categories())
    return [
        CategoryItem(id=c.id, label=c.label, domains=list(c.domains), enabled=c.id in enabled)
        for c in CATEGORIES.values()
    ]


@router.put("/categories")
async def update_categories(
    body: UpdateCategoriesRequest,
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> dict[str, bool]:
    await nullroute.settings_repo.set_many({"blocked_categories": sorted(set(body.enabled))})
    await nullroute.reload_rules_and_profiles()
    return {"ok": True}


@router.get("/threats", response_model=list[ThreatItem])
async def list_threats(
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> list[ThreatItem]:
    rows = await nullroute.threats_repo.list_recent()
    return [ThreatItem(**r, client_name=nullroute.device_name(r["client_ip"])) for r in rows]


@router.delete("/threats")
async def clear_threats(
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> dict[str, bool]:
    await nullroute.threats_repo.clear()
    return {"ok": True}
