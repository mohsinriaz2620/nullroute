"""DNS-over-HTTPS (DoH / 443) Starlette ASGI app and Hypercorn HTTP/2 server (RFC 8484)."""

from __future__ import annotations

import asyncio
import base64
import binascii
import logging

from hypercorn.asyncio import serve as hypercorn_serve
from hypercorn.config import Config as HypercornConfig
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route

from nullroute.dnswire import Message, WireError, min_ttl
from nullroute.transport.base import QueryHandler
from nullroute.transport.clientinfo import ClientInfo

logger = logging.getLogger(__name__)

DNS_MESSAGE_CT = "application/dns-message"
MAX_DOH_BODY_BYTES = 65535


def _extract_client_ip(request: Request) -> str:
    if request.client is not None:
        return request.client.host
    return "127.0.0.1"


def _compute_cache_control(reply_wire: bytes) -> str:
    try:
        msg = Message.unpack(reply_wire)
        ttl = min_ttl(msg, default=0)
        return f"max-age={max(0, ttl)}"
    except WireError:
        return "no-store"


def create_doh_app(handler: QueryHandler) -> Starlette:
    """Create the RFC 8484 Starlette ASGI application mounted at /dns-query."""

    async def dns_query(request: Request) -> Response:
        if request.method == "GET":
            b64 = request.query_params.get("dns")
            if not b64:
                return Response("Missing dns query parameter", status_code=400)
            # Pad unpadded base64url per RFC 8484 §4.1
            padded = b64 + "=" * (-len(b64) % 4)
            try:
                wire = base64.urlsafe_b64decode(padded.encode("ascii"))
            except (binascii.Error, UnicodeEncodeError):
                return Response("Invalid base64url dns parameter", status_code=400)
            if len(wire) > MAX_DOH_BODY_BYTES:
                return Response("DNS query too large", status_code=413)
        elif request.method == "POST":
            ctype = request.headers.get("content-type", "").split(";")[0].strip().lower()
            if ctype != DNS_MESSAGE_CT:
                return Response("Unsupported Media Type", status_code=415)
            wire = await request.body()
            if len(wire) > MAX_DOH_BODY_BYTES:
                return Response("DNS query too large", status_code=413)
            if not wire:
                return Response("Empty DNS message", status_code=400)
        else:
            return Response("Method Not Allowed", status_code=405)

        client = ClientInfo(ip=_extract_client_ip(request), transport="doh")
        reply = await handler.handle(wire, client)
        if reply is None:
            return Response("Malformed DNS message", status_code=400)

        # RFC 8484 §4.2.1: HTTP 200 for any valid DNS reply including NXDOMAIN / SERVFAIL
        return Response(
            content=reply,
            status_code=200,
            media_type=DNS_MESSAGE_CT,
            headers={"Cache-Control": _compute_cache_control(reply)},
        )

    return Starlette(routes=[Route("/dns-query", dns_query, methods=["GET", "POST"])])


class DoHDnsServer:
    """Runs the DoH ASGI app via Hypercorn with HTTP/2 over TLS."""

    def __init__(
        self,
        host: str,
        port: int,
        handler: QueryHandler,
        *,
        certfile: str | None = None,
        keyfile: str | None = None,
    ) -> None:
        self.host = host
        self.port = port
        self.handler = handler
        self.certfile = certfile
        self.keyfile = keyfile
        self.app = create_doh_app(handler)
        self._shutdown_event = asyncio.Event()
        self._task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        cfg = HypercornConfig()
        cfg.bind = [f"{self.host}:{self.port}"]
        if self.certfile and self.keyfile:
            cfg.certfile = self.certfile
            cfg.keyfile = self.keyfile
        cfg.alpn_protocols = ["h2", "http/1.1"]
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
        logger.info("DoH DNS listening on %s:%s", self.host, self.port)

    async def stop(self) -> None:
        self._shutdown_event.set()
        if self._task is not None:
            try:
                await asyncio.wait_for(self._task, timeout=5.0)
            except TimeoutError:
                self._task.cancel()
                await asyncio.gather(self._task, return_exceptions=True)
            self._task = None
