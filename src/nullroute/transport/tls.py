"""TLS context builder with certificate file mtime reload detection."""

from __future__ import annotations

import os
import ssl
from pathlib import Path


class ReloadableTLSContext:
    """Maintains an ssl.SSLContext (TLS 1.2+ / 1.3 preferred) and reloads on mtime changes."""

    def __init__(
        self,
        cert_path: Path | str,
        key_path: Path | str,
        *,
        alpn_protocols: list[str] | None = None,
    ) -> None:
        self.cert_path = Path(cert_path)
        self.key_path = Path(key_path)
        self.alpn_protocols = alpn_protocols
        self._mtimes: tuple[float, float] = (0.0, 0.0)
        self._ctx: ssl.SSLContext | None = None

    def _on_sni(
        self,
        ssl_obj: ssl.SSLObject | ssl.SSLSocket,
        _server_name: str | None,
        _current_ctx: ssl.SSLContext,
    ) -> None:
        if self.check_and_reload() and self._ctx is not None:
            ssl_obj.context = self._ctx

    def _build(self) -> ssl.SSLContext:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_cert_chain(certfile=str(self.cert_path), keyfile=str(self.key_path))
        if self.alpn_protocols:
            ctx.set_alpn_protocols(self.alpn_protocols)
        ctx.sni_callback = self._on_sni
        return ctx

    def get_context(self) -> ssl.SSLContext:
        cert_mtime = os.stat(self.cert_path).st_mtime
        key_mtime = os.stat(self.key_path).st_mtime
        current_mtimes = (cert_mtime, key_mtime)
        if self._ctx is None or current_mtimes != self._mtimes:
            self._ctx = self._build()
            self._mtimes = current_mtimes
        return self._ctx

    def check_and_reload(self) -> bool:
        """Reload if cert or key mtime changed. Returns True if reloaded."""
        if not (self.cert_path.exists() and self.key_path.exists()):
            return False
        cert_mtime = os.stat(self.cert_path).st_mtime
        key_mtime = os.stat(self.key_path).st_mtime
        current_mtimes = (cert_mtime, key_mtime)
        if self._ctx is None or current_mtimes != self._mtimes:
            self._ctx = self._build()
            self._mtimes = current_mtimes
            return True
        return False
