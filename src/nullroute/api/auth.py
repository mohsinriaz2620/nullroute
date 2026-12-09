"""Authentication endpoints: first-run setup, login (rate-limited), logout, me, password."""

from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from nullroute.api.deps import (
    SESSION_COOKIE_NAME,
    extract_session_token,
    get_current_session,
    get_nullroute_app,
)
from nullroute.api.ratelimit import LoginRateLimiter
from nullroute.api.schemas import (
    AuthStatusResponse,
    AuthUserResponse,
    LoginRequest,
    PasswordChangeRequest,
    SetupRequest,
)
from nullroute.storage.repo_users import SessionInfo

if TYPE_CHECKING:
    from nullroute.app import NullRouteApp

router = APIRouter(prefix="/api", tags=["auth"])


def _client_ip(request: Request) -> str:
    return request.client.host if request.client is not None else "127.0.0.1"


def _set_session_cookie(response: Response, token: str, *, secure: bool = False) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="strict",
        secure=secure,
        path="/",
        max_age=86400,
    )


@router.get("/me", response_model=AuthStatusResponse)
async def get_me(
    request: Request,
    nullroute: NullRouteApp = Depends(get_nullroute_app),
) -> AuthStatusResponse:
    has_user = await nullroute.users_repo.has_any_user()
    if not has_user:
        return AuthStatusResponse(authenticated=False, setup_required=True)

    token, _ = extract_session_token(request)
    if not token:
        return AuthStatusResponse(authenticated=False, setup_required=False)

    session = await nullroute.users_repo.get_session(token)
    if session is None:
        return AuthStatusResponse(authenticated=False, setup_required=False)

    return AuthStatusResponse(
        authenticated=True,
        setup_required=False,
        username=session.username,
        csrf_token=session.csrf_token,
    )


@router.post("/setup", response_model=AuthUserResponse)
async def first_run_setup(
    body: SetupRequest,
    request: Request,
    response: Response,
    nullroute: NullRouteApp = Depends(get_nullroute_app),
) -> AuthUserResponse:
    if await nullroute.users_repo.has_any_user():
        raise HTTPException(status_code=409, detail="Admin account already initialized")
    uid = await nullroute.users_repo.create_user(body.username, body.password)
    raw_token, csrf_token = await nullroute.users_repo.create_session(uid)
    _set_session_cookie(response, raw_token, secure=request.url.scheme == "https")
    return AuthUserResponse(username=body.username, csrf_token=csrf_token, setup_required=False)


@router.post("/login", response_model=AuthUserResponse)
async def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    nullroute: NullRouteApp = Depends(get_nullroute_app),
) -> AuthUserResponse:
    limiter: LoginRateLimiter = request.app.state.login_limiter
    ip = _client_ip(request)
    if limiter.is_limited(ip):
        raise HTTPException(
            status_code=429,
            detail="Too many failed login attempts. Try again in 60 seconds.",
        )

    uid = await nullroute.users_repo.verify_credentials(body.username, body.password)
    if uid is None:
        limited = limiter.record_failure(ip)
        if limited:
            raise HTTPException(
                status_code=429,
                detail="Too many failed login attempts. Try again in 60 seconds.",
            )
        raise HTTPException(status_code=401, detail="Invalid username or password")

    limiter.reset(ip)
    raw_token, csrf_token = await nullroute.users_repo.create_session(uid)
    _set_session_cookie(response, raw_token, secure=request.url.scheme == "https")
    return AuthUserResponse(username=body.username, csrf_token=csrf_token, setup_required=False)


@router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> dict[str, bool]:
    token, _ = extract_session_token(request)
    if token:
        await nullroute.users_repo.delete_session(token)
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return {"ok": True}


@router.post("/password")
async def change_password(
    body: PasswordChangeRequest,
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    session: SessionInfo = Depends(get_current_session),
) -> dict[str, bool]:
    uid = await nullroute.users_repo.verify_credentials(session.username, body.current_password)
    if uid is None:
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    await nullroute.users_repo.update_password(uid, body.new_password)
    return {"ok": True}
