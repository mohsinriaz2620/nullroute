"""Async blocklist downloader, cache, off-loop parser, and snapshot builder."""

from __future__ import annotations

import asyncio
import hashlib
import logging
import time
from dataclasses import dataclass
from pathlib import Path

import httpx

from nullroute.filtering.engine import FilterEngine, build_snapshot
from nullroute.filtering.normalize import normalize_domain
from nullroute.filtering.parser_adblock import parse_adblock
from nullroute.filtering.parser_hosts import parse_hosts
from nullroute.filtering.snapshot import FilterSnapshot
from nullroute.filtering.suffixset import SuffixSet

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class BlocklistSource:
    id: int
    name: str
    url: str
    fmt: str = "hosts"  # "hosts" | "adblock"
    enabled: bool = True
    etag: str | None = None
    last_modified: str | None = None


@dataclass(slots=True)
class UserRulesBundle:
    allow_exact: list[str]
    allow_suffix: list[str]
    deny_exact: list[str]
    deny_suffix: list[str]
    regex_patterns: list[str]


@dataclass(slots=True)
class ListSyncResult:
    source_id: int
    success: bool
    not_modified: bool = False
    domain_count: int = 0
    etag: str | None = None
    last_modified: str | None = None
    error: str | None = None


def _cache_path(cache_dir: Path, url: str) -> Path:
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:24]
    return cache_dir / f"{digest}.txt"


def _parse_and_build_sync(
    sources: list[BlocklistSource],
    cache_dir: Path,
    user_rules: UserRulesBundle,
) -> tuple[FilterSnapshot, dict[int, int]]:
    """CPU-bound parsing and snapshot construction run off the event loop."""
    allow_exact: set[str] = set()
    allow_suffix: set[str] = set()
    deny_exact: set[str] = set()
    deny_suffix: set[str] = set()
    domain_list_ids: dict[str, int] = {}
    extra_list_sets: dict[int, SuffixSet] = {}
    counts_by_list: dict[int, int] = {}

    for src in sources:
        path = _cache_path(cache_dir, src.url)
        if not path.exists():
            continue
        if not src.enabled:
            extra_domains: set[str] = set()
            with path.open("r", encoding="utf-8", errors="ignore") as fh:
                if src.fmt == "adblock":
                    for domain, is_allow in parse_adblock(fh):
                        if not is_allow:
                            extra_domains.add(domain)
                else:
                    for domain in parse_hosts(fh):
                        extra_domains.add(domain)
            if extra_domains:
                extra_list_sets[src.id] = SuffixSet(extra_domains)
            continue
        list_count = 0
        with path.open("r", encoding="utf-8", errors="ignore") as fh:
            if src.fmt == "adblock":
                for domain, is_allow in parse_adblock(fh):
                    if is_allow:
                        allow_suffix.add(domain)
                    else:
                        deny_suffix.add(domain)
                        domain_list_ids.setdefault(domain, src.id)
                        list_count += 1
            else:
                for domain in parse_hosts(fh):
                    deny_exact.add(domain)
                    domain_list_ids.setdefault(domain, src.id)
                    list_count += 1
        counts_by_list[src.id] = list_count

    for d in user_rules.allow_exact:
        if (norm := normalize_domain(d)) is not None:
            allow_exact.add(norm)
    for d in user_rules.allow_suffix:
        if (norm := normalize_domain(d)) is not None:
            allow_suffix.add(norm)
    for d in user_rules.deny_exact:
        if (norm := normalize_domain(d)) is not None:
            deny_exact.add(norm)
    for d in user_rules.deny_suffix:
        if (norm := normalize_domain(d)) is not None:
            deny_suffix.add(norm)

    snapshot = build_snapshot(
        allow_exact=allow_exact,
        allow_suffix=allow_suffix,
        deny_exact=deny_exact,
        deny_suffix=deny_suffix,
        regex_patterns=user_rules.regex_patterns,
        domain_list_ids=domain_list_ids,
        extra_list_sets=extra_list_sets or None,
    )
    return snapshot, counts_by_list


class BlocklistLoader:
    """Downloads blocklists with conditional HTTP headers and swaps FilterEngine snapshots."""

    def __init__(self, cache_dir: Path, engine: FilterEngine) -> None:
        self.cache_dir = cache_dir
        self.engine = engine
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def is_stale(self, src: BlocklistSource, max_age_seconds: float) -> bool:
        """True when a list was never downloaded or its cached copy is too old."""
        try:
            age = time.time() - _cache_path(self.cache_dir, src.url).stat().st_mtime
        except FileNotFoundError:
            return True
        return age > max_age_seconds

    async def download_source(
        self,
        src: BlocklistSource,
        client: httpx.AsyncClient | None = None,
    ) -> ListSyncResult:
        headers: dict[str, str] = {}
        cached = await asyncio.to_thread(_cache_path(self.cache_dir, src.url).exists)
        if cached and src.etag:
            headers["If-None-Match"] = src.etag
        if cached and src.last_modified:
            headers["If-Modified-Since"] = src.last_modified

        owns_client = client is None
        http = client or httpx.AsyncClient(http2=True, timeout=20.0, follow_redirects=True)
        try:
            resp = await http.get(src.url, headers=headers)
            if resp.status_code == 304:
                await asyncio.to_thread(_cache_path(self.cache_dir, src.url).touch)
                return ListSyncResult(
                    source_id=src.id,
                    success=True,
                    not_modified=True,
                    etag=src.etag,
                    last_modified=src.last_modified,
                )
            resp.raise_for_status()
            target = _cache_path(self.cache_dir, src.url)
            tmp = target.with_suffix(".tmp")
            await asyncio.to_thread(tmp.write_bytes, resp.content)
            await asyncio.to_thread(tmp.replace, target)
            return ListSyncResult(
                source_id=src.id,
                success=True,
                not_modified=False,
                etag=resp.headers.get("ETag"),
                last_modified=resp.headers.get("Last-Modified"),
            )
        except Exception as exc:
            logger.warning("Blocklist download failed for %s (%s): %s", src.name, src.url, exc)
            return ListSyncResult(source_id=src.id, success=False, error=str(exc))
        finally:
            if owns_client:
                await http.aclose()

    async def rebuild_snapshot(
        self,
        sources: list[BlocklistSource],
        user_rules: UserRulesBundle,
    ) -> dict[int, int]:
        """Parse cached blocklists + user rules off-loop and swap engine snapshot.

        If building fails, the previous live snapshot stays untouched (NFR-06).
        """
        snapshot, counts_by_list = await asyncio.to_thread(
            _parse_and_build_sync, sources, self.cache_dir, user_rules
        )
        self.engine.swap(snapshot)
        return counts_by_list
