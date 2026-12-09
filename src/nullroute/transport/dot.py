"""DNS-over-TLS (DoT / 853) listener reusing TCP 2-byte length framing."""

from __future__ import annotations

import ssl

from nullroute.transport.base import QueryHandler
from nullroute.transport.tcp import TcpDnsServer


class DoTDnsServer(TcpDnsServer):
    """RFC 7858 DNS-over-TLS server."""

    def __init__(
        self,
        host: str,
        port: int,
        handler: QueryHandler,
        ssl_context: ssl.SSLContext,
        *,
        idle_timeout: float = 15.0,
        max_connections: int = 512,
    ) -> None:
        super().__init__(
            host=host,
            port=port,
            handler=handler,
            idle_timeout=idle_timeout,
            max_connections=max_connections,
            ssl_context=ssl_context,
            transport_name="dot",
        )
