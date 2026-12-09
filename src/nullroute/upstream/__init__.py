"""Upstream DNS clients and forwarder package."""

from nullroute.upstream.doh_client import DoHUpstreamClient
from nullroute.upstream.dot_client import DoTUpstreamClient
from nullroute.upstream.forwarder import (
    AllUpstreamsFailedError,
    ForwardStrategy,
    UpstreamForwarder,
    UpstreamResponse,
    build_upstream_client,
)
from nullroute.upstream.health import UpstreamHealth
from nullroute.upstream.plain import PlainUpstreamClient, UpstreamClient

__all__ = [
    "AllUpstreamsFailedError",
    "DoHUpstreamClient",
    "DoTUpstreamClient",
    "ForwardStrategy",
    "PlainUpstreamClient",
    "UpstreamClient",
    "UpstreamForwarder",
    "UpstreamHealth",
    "UpstreamResponse",
    "build_upstream_client",
]
