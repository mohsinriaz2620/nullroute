"""Global filtering pause and resume endpoints."""

from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends

from nullroute.api.deps import get_current_session, get_nullroute_app
from nullroute.api.schemas import PauseRequest, PauseStatusResponse
from nullroute.storage.repo_users import SessionInfo

if TYPE_CHECKING:
    from nullroute.app import NullRouteApp

router = APIRouter(prefix="/api/pause", tags=["pause"])


@router.get("", response_model=PauseStatusResponse)
async def get_pause_status(
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> PauseStatusResponse:
    until = nullroute.pipeline.paused_until
    return PauseStatusResponse(paused=until is not None, paused_until=until)


@router.post("", response_model=PauseStatusResponse)
async def pause_filtering(
    body: PauseRequest,
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> PauseStatusResponse:
    until = nullroute.pipeline.pause(body.minutes)
    return PauseStatusResponse(paused=True, paused_until=until)


@router.delete("", response_model=PauseStatusResponse)
async def resume_filtering(
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> PauseStatusResponse:
    nullroute.pipeline.resume()
    return PauseStatusResponse(paused=False, paused_until=None)
