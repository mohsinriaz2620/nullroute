"""Dashboard summary, timeseries, and top-N statistics endpoints."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal

from fastapi import APIRouter, Depends, Query

from nullroute.api.deps import get_current_session, get_nullroute_app
from nullroute.api.schemas import StatsSummaryResponse, TimeseriesPoint, TopItem
from nullroute.storage.repo_users import SessionInfo

if TYPE_CHECKING:
    from nullroute.app import NullRouteApp

router = APIRouter(prefix="/api/stats", tags=["stats"])


@router.get("/summary", response_model=StatsSummaryResponse)
async def get_summary(
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> StatsSummaryResponse:
    data = nullroute.stats.summary(blocklist_size=nullroute.filter_engine.snapshot.counts.total)
    return StatsSummaryResponse(**data, paused_until=nullroute.pipeline.paused_until)


@router.get("/timeseries", response_model=list[TimeseriesPoint])
async def get_timeseries(
    range: Literal["1h", "6h", "24h"] = Query(default="24h"),
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> list[TimeseriesPoint]:
    hours = {"1h": 1, "6h": 6, "24h": 24}[range]
    return [TimeseriesPoint(**pt) for pt in nullroute.stats.timeseries(hours=hours)]


@router.get("/top", response_model=list[TopItem])
async def get_top(
    kind: Literal["blocked", "domains", "clients"] = Query(default="blocked"),
    limit: int = Query(default=10, ge=1, le=50),
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> list[TopItem]:
    return [
        TopItem(**item, label=nullroute.device_name(item["name"]) if kind == "clients" else None)
        for item in nullroute.stats.top(kind=kind, limit=limit)
    ]
