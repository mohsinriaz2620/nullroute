"""Shared handler protocol for all DNS transports."""

from __future__ import annotations

from typing import Protocol

from nullroute.transport.clientinfo import ClientInfo


class QueryHandler(Protocol):
    async def handle(self, wire: bytes, client: ClientInfo) -> bytes | None: ...
