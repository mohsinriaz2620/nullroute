"""Typed Pydantic v2 configuration models for NullRoute."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator


def parse_host_port(addr: str) -> tuple[str, int]:
    """Split 'host:port' (supporting IPv6 '[::]:53') into (host, port)."""
    s = addr.strip()
    if s.startswith("["):
        end = s.index("]")
        host = s[1:end]
        port = int(s[end + 2 :])
        return host, port
    host, port_str = s.rsplit(":", 1)
    return host, int(port_str)


class ListenConfig(BaseModel):
    udp_tcp: str = "0.0.0.0:53"
    dot: str | None = "0.0.0.0:853"
    doh: str | None = "0.0.0.0:443"

    @field_validator("udp_tcp", "dot", "doh")
    @classmethod
    def _validate_addr(cls, v: str | None) -> str | None:
        if v is not None:
            _, port = parse_host_port(v)
            if not (1 <= port <= 65535):
                raise ValueError(f"Invalid port in {v}")
        return v


class TlsConfig(BaseModel):
    cert: str = "data/certs/server.crt"
    key: str = "data/certs/server.key"


class UpstreamsConfig(BaseModel):
    strategy: Literal["failover", "race"] = "failover"
    timeout_ms: int = Field(default=2500, ge=100, le=30000)
    servers: list[str] = Field(
        default_factory=lambda: [
            "tls://1.1.1.1:853",
            "https://dns.quad9.net/dns-query",
        ]
    )


class BlockingConfig(BaseModel):
    mode: Literal["null", "nxdomain", "refused", "nodata", "custom"] = "null"
    ttl: int = Field(default=300, ge=0, le=86400)
    custom_ipv4: str = "0.0.0.0"
    custom_ipv6: str = "::"


class CacheConfig(BaseModel):
    max_entries: int = Field(default=100_000, ge=100, le=2_000_000)
    optimistic: bool = True
    optimistic_ttl: int = Field(default=30, ge=1, le=300)


class TelemetryConfig(BaseModel):
    privacy: Literal["full", "anonymized", "counters"] = "anonymized"
    retention_days: int = Field(default=7, ge=1, le=365)


class StorageConfig(BaseModel):
    db_path: str = "data/nullroute.db"
    blocklist_dir: str = "data/blocklists"
    blocklists_config: str = "configs/blocklists.yaml"
    blocklist_refresh_hours: int = Field(default=24, ge=0, le=720)  # 0 disables auto-sync


class ApiConfig(BaseModel):
    listen: str = "127.0.0.1:8080"
    metrics: str | None = "127.0.0.1:9090"


class GatewayConfig(BaseModel):
    """Linux only: drive the nftables sets from deploy/firewall/nftables-gateway.conf."""

    enabled: bool = False


class RuntimeConfig(BaseModel):
    use_uvloop: bool = True


class NullRouteConfig(BaseModel):
    listen: ListenConfig = Field(default_factory=ListenConfig)
    tls: TlsConfig = Field(default_factory=TlsConfig)
    upstreams: UpstreamsConfig = Field(default_factory=UpstreamsConfig)
    blocking: BlockingConfig = Field(default_factory=BlockingConfig)
    cache: CacheConfig = Field(default_factory=CacheConfig)
    telemetry: TelemetryConfig = Field(default_factory=TelemetryConfig)
    storage: StorageConfig = Field(default_factory=StorageConfig)
    api: ApiConfig = Field(default_factory=ApiConfig)
    gateway: GatewayConfig = Field(default_factory=GatewayConfig)
    runtime: RuntimeConfig = Field(default_factory=RuntimeConfig)
