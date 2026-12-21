"""Paginated, searchable, and filterable query log endpoint."""

from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, Query

from nullroute.api.deps import get_current_session, get_nullroute_app
from nullroute.api.schemas import LogsPageResponse, QueryLogItem
from nullroute.storage.repo_users import SessionInfo

if TYPE_CHECKING:
    from nullroute.app import NullRouteApp

router = APIRouter(prefix="/api", tags=["logs"])


@router.get("/logs", response_model=LogsPageResponse)
async def list_logs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    q: str | None = Query(default=None),
    action: str | None = Query(default=None),
    client: str | None = Query(default=None),
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> LogsPageResponse:
    items, total = await nullroute.logs_repo.query_logs(
        page=page,
        page_size=page_size,
        q=q,
        action=action,
        client=client,
    )
    return LogsPageResponse(
        items=[
            QueryLogItem(**row, client_name=nullroute.device_name(row["client_ip"])) for row in items
        ],
        total=total,
        page=page,
        page_size=page_size,
    )
