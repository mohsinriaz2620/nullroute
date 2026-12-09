"""DNS-over-HTTPS (DoH) upstream client using HTTP/2 POST application/dns-message."""

from __future__ import annotations

import ssl

import httpx


class DoHUpstreamClient:
    """Async DoH upstream client (RFC 8484) with persistent HTTP/2 keep-alive."""

    def __init__(
        self,
        url: str,
        *,
        verify: bool | ssl.SSLContext = True,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.uri = url
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(
            http2=True,
            verify=verify,
            headers={
                "Content-Type": "application/dns-message",
                "Accept": "application/dns-message",
            },
        )

    async def exchange(self, wire: bytes, timeout: float) -> bytes:
        resp = await self._client.post(
            self.uri,
            content=wire,
            headers={
                "Content-Type": "application/dns-message",
                "Accept": "application/dns-message",
            },
            timeout=timeout,
        )
        resp.raise_for_status()
        return resp.content

    async def close(self) -> None:
        if self._owns_client:
            await self._client.aclose()
