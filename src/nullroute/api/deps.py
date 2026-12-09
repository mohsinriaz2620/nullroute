"""FastAPI dependency providers for NullRouteApp, session auth, and CSRF verification."""

from __future__ import annotations

import secrets
from typing import TYPE_CHECKING

from fastapi import Depends, HTTPException, Request

from nullroute.storage.repo_users import SessionInfo

if TYPE_CHECKING:
    from nullroute.app import NullRouteApp

SESSION_COOKIE_NAME = "nullroute_session"
CSRF_HEADER_NAME = "x-csrf-token"


def get_nullroute_app(request: Request) -> NullRouteApp:
    app: NullRouteApp = request.app.state.nullroute
    return app


def extract_session_token(request: Request) -> tuple[str | None, bool]:
    """Return (token, used_cookie). Supports HttpOnly cookie or Bearer header for CLI."""
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        if token:
            return token, False
    cookie_token = request.cookies.get(SESSION_COOKIE_NAME)
    if cookie_token:
        return cookie_token, True
    return None, False


async def get_current_session(
    request: Request,
    nullroute: NullRouteApp = Depends(get_nullroute_app),
) -> SessionInfo:
    token, used_cookie = extract_session_token(request)
    if not token:
        raise HTTPException(status_code=401, detail="Authentication required")

    session = await nullroute.users_repo.get_session(token)
    if session is None:
        raise HTTPException(status_code=401, detail="Invalid or expired session")

    # Enforce CSRF header on all state-changing cookie-authenticated requests
    if used_cookie and request.method.upper() not in ("GET", "HEAD", "OPTIONS"):
        csrf = request.headers.get(CSRF_HEADER_NAME, "")
        if not csrf or not secrets.compare_digest(csrf, session.csrf_token):
            raise HTTPException(status_code=403, detail="Invalid or missing CSRF token")

    return session
