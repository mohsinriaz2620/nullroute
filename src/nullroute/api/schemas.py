"""Pydantic v2 request and response schemas for the NullRoute Admin API."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field

from nullroute.filtering import normalize_domain
from nullroute.filtering.categories import CATEGORIES


def _clean_domain(value: str) -> str:
    """Accept a domain or a pasted URL and return the bare domain."""
    host = value.strip().split("://")[-1].split("/")[0].split("?")[0].split(":")[0]
    norm = normalize_domain(host.removeprefix("www."))
    if norm is None or "." not in norm:
        raise ValueError(f"Not a valid domain: {value}")
    return norm


def _known_category(value: str) -> str:
    if value not in CATEGORIES:
        raise ValueError(f"Unknown category: {value}")
    return value


DomainStr = Annotated[str, Field(max_length=512), AfterValidator(_clean_domain)]
CategoryId = Annotated[str, AfterValidator(_known_category)]
TimeStr = Annotated[str, Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class SetupRequest(BaseModel):
    username: str = Field(default="admin", min_length=1, max_length=64)
    password: str = Field(min_length=8, max_length=256)


class AuthUserResponse(BaseModel):
    username: str
    csrf_token: str
    setup_required: bool = False


class AuthStatusResponse(BaseModel):
    authenticated: bool
    setup_required: bool
    username: str | None = None
    csrf_token: str | None = None


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=8, max_length=256)


class StatsSummaryResponse(BaseModel):
    total_queries: int
    blocked_queries: int
    cached_queries: int
    allowed_queries: int
    error_queries: int
    blocked_pct: float
    cache_hit_pct: float
    avg_latency_ms: float
    blocklist_size: int
    paused_until: float | None = None


class TimeseriesPoint(BaseModel):
    ts: int
    total: int
    allowed: int
    blocked: int
    cached: int
    error: int


class TopItem(BaseModel):
    name: str
    count: int
    label: str | None = None


class QueryLogItem(BaseModel):
    id: int
    ts: float
    client_ip: str
    client_name: str | None = None
    transport: str
    qname: str
    qtype: int
    action: str
    rcode: int
    reason: str
    matched_rule: str | None = None
    list_id: int | None = None
    cname_chain: list[str] = Field(default_factory=list)
    upstream: str | None = None
    latency_ms: float


class LogsPageResponse(BaseModel):
    items: list[QueryLogItem]
    total: int
    page: int
    page_size: int


class RuleItem(BaseModel):
    id: int
    kind: Literal["allow", "deny", "regex"]
    match_type: Literal["exact", "suffix", "regex"]
    value: str
    comment: str = ""
    enabled: bool = True
    created_at: float


class CreateRuleRequest(BaseModel):
    kind: Literal["allow", "deny", "regex"]
    match_type: Literal["exact", "suffix", "regex"] = "suffix"
    value: str = Field(min_length=1, max_length=256)
    comment: str = Field(default="", max_length=256)


class TestRuleRequest(BaseModel):
    domain: str = Field(min_length=1, max_length=255)


class TestRuleResponse(BaseModel):
    domain: str
    blocked: bool
    allowlisted: bool
    stage: str
    matched_rule: str | None = None


class BlocklistItem(BaseModel):
    id: int
    name: str
    url: str
    fmt: Literal["hosts", "adblock"]
    enabled: bool
    domain_count: int
    last_synced_at: float | None = None
    last_error: str | None = None


class CreateBlocklistRequest(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    url: str = Field(min_length=8, max_length=512)
    fmt: Literal["hosts", "adblock"] = "hosts"
    enabled: bool = True


class UpdateBlocklistRequest(BaseModel):
    enabled: bool | None = None
    name: str | None = Field(default=None, min_length=1, max_length=128)


class SyncListsResponse(BaseModel):
    synced: int
    failed: int
    total_rules: int


class ScheduleModel(BaseModel):
    days: list[Annotated[int, Field(ge=0, le=6)]] = Field(min_length=1, max_length=7)
    start: TimeStr
    end: TimeStr
    action: Literal["block_all", "rules"] = "block_all"


class DevicePolicyModel(BaseModel):
    block_domains: list[DomainStr] = Field(default_factory=list, max_length=500)
    allow_domains: list[DomainStr] = Field(default_factory=list, max_length=500)
    categories: list[CategoryId] = Field(default_factory=list)
    allow_only: bool = False
    block_all: bool = False
    schedule: ScheduleModel | None = None


class DeviceItem(BaseModel):
    ip: str
    name: str | None = None
    first_seen: float
    last_seen: float
    queries: int
    blocked: int


class CategoryItem(BaseModel):
    id: str
    label: str
    domains: list[str]
    enabled: bool


class UpdateCategoriesRequest(BaseModel):
    enabled: list[CategoryId]


class ThreatItem(BaseModel):
    id: int
    ts: float
    client_ip: str
    client_name: str | None = None
    kind: str
    severity: Literal["high", "medium", "low"]
    domain: str
    detail: str


class ClientProfileItem(BaseModel):
    id: int
    name: str
    network: str
    blocking_mode: str | None = None
    extra_lists: list[int] = Field(default_factory=list)
    paused_until: float | None = None
    policy: DevicePolicyModel = Field(default_factory=DevicePolicyModel)
    internet_off: bool = False


class CreateClientProfileRequest(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    network: str = Field(min_length=1, max_length=64)
    blocking_mode: Literal["null", "nxdomain", "refused", "nodata", "custom"] | None = None
    extra_lists: list[int] = Field(default_factory=list)
    policy: DevicePolicyModel = Field(default_factory=DevicePolicyModel)


class UpdateClientProfileRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    network: str | None = Field(default=None, min_length=1, max_length=64)
    blocking_mode: Literal["null", "nxdomain", "refused", "nodata", "custom"] | None = None
    clear_blocking_mode: bool = False
    extra_lists: list[int] | None = None
    policy: DevicePolicyModel | None = None
    pause_minutes: int | None = Field(default=None, ge=1, le=1440)
    clear_pause: bool = False


class SettingsResponse(BaseModel):
    blocking_mode: Literal["null", "nxdomain", "refused", "nodata", "custom"]
    blocked_ttl: int
    custom_ipv4: str
    custom_ipv6: str
    optimistic_cache: bool
    optimistic_ttl: int
    privacy: Literal["full", "anonymized", "counters"]
    upstream_strategy: Literal["failover", "race"]
    upstreams: list[str]


class UpdateSettingsRequest(BaseModel):
    blocking_mode: Literal["null", "nxdomain", "refused", "nodata", "custom"] | None = None
    blocked_ttl: int | None = Field(default=None, ge=0, le=86400)
    custom_ipv4: str | None = None
    custom_ipv6: str | None = None
    optimistic_cache: bool | None = None
    optimistic_ttl: int | None = Field(default=None, ge=1, le=300)
    privacy: Literal["full", "anonymized", "counters"] | None = None
    upstream_strategy: Literal["failover", "race"] | None = None
    upstreams: list[str] | None = None


class PauseRequest(BaseModel):
    minutes: int = Field(ge=1, le=1440)


class PauseStatusResponse(BaseModel):
    paused: bool
    paused_until: float | None = None


class DiagnosticsQueryRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    type: Literal["A", "AAAA", "CNAME", "MX", "TXT", "NS", "PTR", "SOA", "HTTPS"] = "A"
    skip_cache: bool = False


class ParsedHeaderInfo(BaseModel):
    id: int
    qr: int
    opcode: int
    aa: int
    tc: int
    rd: int
    ra: int
    z: int
    ad: int
    cd: int
    rcode: int
    qdcount: int
    ancount: int
    nscount: int
    arcount: int
    raw_hex: str


class AnswerRecordInfo(BaseModel):
    name: str
    rtype: str
    ttl: int
    data: str


class DiagnosticsQueryResponse(BaseModel):
    qname: str
    qtype: str
    action: str
    reason: str
    rcode: str
    matched_rule: str | None = None
    cname_chain: list[str] = Field(default_factory=list)
    upstream: str | None = None
    stage_timings_ms: dict[str, float]
    total_ms: float
    header: ParsedHeaderInfo | None = None
    answers: list[AnswerRecordInfo] = Field(default_factory=list)
    hex_dump: str = ""
