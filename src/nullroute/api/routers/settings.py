"""Runtime settings GET/PUT endpoints."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal, cast

from fastapi import APIRouter, Depends, HTTPException

from nullroute.api.deps import get_current_session, get_nullroute_app
from nullroute.api.schemas import SettingsResponse, UpdateSettingsRequest
from nullroute.storage.repo_users import SessionInfo
from nullroute.telemetry.privacy import PrivacyLevel
from nullroute.upstream import UpstreamForwarder

if TYPE_CHECKING:
    from nullroute.app import NullRouteApp

router = APIRouter(prefix="/api/settings", tags=["settings"])


def _current_settings(nullroute: NullRouteApp) -> SettingsResponse:
    return SettingsResponse(
        blocking_mode=cast(
            Literal["null", "nxdomain", "refused", "nodata", "custom"],
            nullroute.pipeline.settings.blocking_mode,
        ),
        blocked_ttl=nullroute.pipeline.settings.blocked_ttl,
        custom_ipv4=nullroute.pipeline.settings.custom_ipv4,
        custom_ipv6=nullroute.pipeline.settings.custom_ipv6,
        optimistic_cache=nullroute.pipeline.settings.optimistic_cache,
        optimistic_ttl=nullroute.pipeline.settings.optimistic_ttl,
        privacy=nullroute.telemetry_collector.privacy.value,
        upstream_strategy=nullroute.forwarder.strategy.value,
        upstreams=[c.uri for c in nullroute.forwarder.clients],
    )


@router.get("", response_model=SettingsResponse)
async def get_settings(
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> SettingsResponse:
    return _current_settings(nullroute)


@router.put("", response_model=SettingsResponse)
async def update_settings(
    body: UpdateSettingsRequest,
    nullroute: NullRouteApp = Depends(get_nullroute_app),
    _session: SessionInfo = Depends(get_current_session),
) -> SettingsResponse:
    ps = nullroute.pipeline.settings
    if body.blocking_mode is not None:
        ps.blocking_mode = body.blocking_mode
    if body.blocked_ttl is not None:
        ps.blocked_ttl = body.blocked_ttl
    if body.custom_ipv4 is not None:
        ps.custom_ipv4 = body.custom_ipv4
    if body.custom_ipv6 is not None:
        ps.custom_ipv6 = body.custom_ipv6
    if body.optimistic_cache is not None:
        ps.optimistic_cache = body.optimistic_cache
        nullroute.cache.optimistic = body.optimistic_cache
    if body.optimistic_ttl is not None:
        ps.optimistic_ttl = body.optimistic_ttl
    if body.privacy is not None:
        nullroute.telemetry_collector.privacy = PrivacyLevel(body.privacy)

    if body.upstreams is not None or body.upstream_strategy is not None:
        uris = body.upstreams if body.upstreams is not None else [c.uri for c in nullroute.forwarder.clients]
        strategy = body.upstream_strategy or nullroute.forwarder.strategy.value
        try:
            new_fwd = UpstreamForwarder.from_uris(
                uris, strategy=strategy, timeout_ms=nullroute.config.upstreams.timeout_ms
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        old_fwd = nullroute.forwarder
        nullroute.forwarder = new_fwd
        nullroute.pipeline.forwarder = new_fwd
        await old_fwd.close()

    await nullroute.settings_repo.set_many(
        {
            "blocking_mode": ps.blocking_mode,
            "blocked_ttl": ps.blocked_ttl,
            "custom_ipv4": ps.custom_ipv4,
            "custom_ipv6": ps.custom_ipv6,
            "optimistic_cache": ps.optimistic_cache,
            "optimistic_ttl": ps.optimistic_ttl,
            "privacy": nullroute.telemetry_collector.privacy.value,
            "upstream_strategy": nullroute.forwarder.strategy.value,
            "upstreams": [c.uri for c in nullroute.forwarder.clients],
        }
    )

    return _current_settings(nullroute)
