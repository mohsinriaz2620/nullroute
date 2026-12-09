"""Server-Sent Events (SSE) live query stream endpoint."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from nullroute.api.deps import get_current_session, get_nullroute_app
from nullroute.storage.repo_users import SessionInfo

if TYPE_CHECKING:
    from nullroute.app import NullRouteApp

router = APIRouter(prefix="/api", tags=["stream"])


@router.get("/stream")
async def stream_events(
    request: Request,
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> StreamingResponse:
    queue = nullroute.stats.subscribe()

    async def event_generator() -> AsyncIterator[str]:
        try:
            # Send recent snapshot immediately so UI populates on connect
            for item in reversed(nullroute.stats.recent_events()[:20]):
                yield f"data: {json.dumps(item)}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"data: {json.dumps(event)}\n\n"
                except TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            nullroute.stats.unsubscribe(queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
