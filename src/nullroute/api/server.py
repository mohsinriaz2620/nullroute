"""FastAPI Admin API factory and Hypercorn server wrapper."""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import TYPE_CHECKING

from fastapi import Depends, FastAPI
from hypercorn.asyncio import serve as hypercorn_serve
from hypercorn.config import Config as HypercornConfig

from nullroute.api import auth, sse
from nullroute.api.deps import get_current_session, get_nullroute_app
from nullroute.api.middleware import SecurityHeadersMiddleware
from nullroute.api.ratelimit import LoginRateLimiter
from nullroute.api.routers import (
    clients,
    controls,
    diagnostics,
    lists,
    logs,
    pause,
    rules,
    settings,
    stats,
)
from nullroute.api.static import mount_spa_static
from nullroute.storage.repo_users import SessionInfo

if TYPE_CHECKING:
    from nullroute.app import NullRouteApp

logger = logging.getLogger(__name__)


def create_api_app(nullroute: NullRouteApp, *, static_dir: Path | None = None) -> FastAPI:
    """Create the locked-down FastAPI Admin API and SPA server."""
    app = FastAPI(
        title="NullRoute Admin API",
        version="0.1.0",
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
    )
    app.state.nullroute = nullroute
    app.state.login_limiter = LoginRateLimiter(max_attempts=5, window_seconds=60.0)
    app.add_middleware(SecurityHeadersMiddleware)

    app.include_router(auth.router)
    app.include_router(stats.router)
    app.include_router(logs.router)
    app.include_router(rules.router)
    app.include_router(lists.router)
    app.include_router(clients.router)
    app.include_router(controls.router)
    app.include_router(settings.router)
    app.include_router(pause.router)
    app.include_router(diagnostics.router)
    app.include_router(sse.router)

    @app.post("/api/reload", tags=["admin"])
    async def trigger_reload(
        nullroute_app: NullRouteApp = Depends(get_nullroute_app),
        _session: SessionInfo = Depends(get_current_session),
    ) -> dict[str, int | bool]:
        await nullroute_app.reload_config()
        return {"ok": True, "rules": nullroute_app.filter_engine.snapshot.counts.total}

    mount_spa_static(app, static_dir=static_dir)
    return app


class AdminApiServer:
    """Runs the FastAPI admin plane via Hypercorn bound to loopback or LAN."""

    def __init__(self, host: str, port: int, nullroute: NullRouteApp) -> None:
        self.host = host
        self.port = port
        self.app = create_api_app(nullroute)
        self._shutdown_event = asyncio.Event()
        self._task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        cfg = HypercornConfig()
        cfg.bind = [f"{self.host}:{self.port}"]
        cfg.accesslog = None
        cfg.errorlog = "-"
        self._shutdown_event = asyncio.Event()
        self._task = asyncio.create_task(
            hypercorn_serve(
                self.app,  # type: ignore[arg-type]
                cfg,
                shutdown_trigger=self._shutdown_event.wait,
            )
        )
        logger.info("Admin API listening on http://%s:%s", self.host, self.port)

    async def stop(self) -> None:
        self._shutdown_event.set()
        if self._task is not None:
            try:
                await asyncio.wait_for(self._task, timeout=5.0)
            except TimeoutError:
                self._task.cancel()
                await asyncio.gather(self._task, return_exceptions=True)
            self._task = None
