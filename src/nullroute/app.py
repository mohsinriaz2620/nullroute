"""Composition root and application lifecycle for NullRoute."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import signal
from pathlib import Path
from typing import Any

from nullroute.cache import DnsCache, OptimisticRefresher
from nullroute.config import (
    NullRouteConfig,
    load_blocklist_defaults,
    load_config,
    parse_host_port,
    register_reload_handler,
)
from nullroute.filtering import BlocklistLoader, FilterEngine
from nullroute.filtering.categories import CATEGORIES, category_domains
from nullroute.gateway import GatewayFirewall
from nullroute.pipeline import DnsPipeline
from nullroute.pipeline.resolver import PipelineSettings
from nullroute.profiles import ProfileMatcher
from nullroute.storage import (
    ClientsRepo,
    Database,
    ListsRepo,
    LogsRepo,
    RetentionTask,
    RulesRepo,
    SettingsRepo,
    ThreatsRepo,
    UsersRepo,
    apply_migrations,
)
from nullroute.telemetry import (
    BLOCKLIST_DOMAINS,
    LiveStats,
    MetricsServer,
    PrivacyLevel,
    TelemetryCollector,
    TelemetryRingBuffer,
    TelemetryWriter,
)
from nullroute.transport import (
    DoHDnsServer,
    DoTDnsServer,
    ManagedListener,
    ReloadableTLSContext,
    TcpDnsServer,
    TransportSupervisor,
    UdpDnsServer,
)
from nullroute.upstream import UpstreamForwarder

logger = logging.getLogger(__name__)


class NullRouteApp:
    """Wires all NullRoute subsystems inside a single asyncio event loop."""

    def __init__(self, config: NullRouteConfig, config_path: Path | None = None) -> None:
        self.config = config
        self.config_path = config_path

        self.db = Database(config.storage.db_path)
        self.rules_repo = RulesRepo(self.db)
        self.lists_repo = ListsRepo(self.db)
        self.clients_repo = ClientsRepo(self.db)
        self.logs_repo = LogsRepo(self.db)
        self.users_repo = UsersRepo(self.db)
        self.settings_repo = SettingsRepo(self.db)
        self.threats_repo = ThreatsRepo(self.db)

        self.filter_engine = FilterEngine()
        self.blocklist_loader = BlocklistLoader(
            Path(config.storage.blocklist_dir), self.filter_engine
        )
        self.profiles = ProfileMatcher()
        self.cache = DnsCache(
            max_entries=config.cache.max_entries,
            optimistic=config.cache.optimistic,
        )
        self.refresher = OptimisticRefresher()
        self.forwarder = UpstreamForwarder.from_uris(
            config.upstreams.servers,
            strategy=config.upstreams.strategy,
            timeout_ms=config.upstreams.timeout_ms,
        )

        self.ringbuffer = TelemetryRingBuffer()
        self.stats = LiveStats()
        self.telemetry_collector = TelemetryCollector(
            ringbuffer=self.ringbuffer,
            stats=self.stats,
            privacy=config.telemetry.privacy,
            name_for=self.device_name,
        )
        self.telemetry_writer = TelemetryWriter(
            self.ringbuffer,
            self.logs_repo,
            collector=self.telemetry_collector,
            threats_repo=self.threats_repo,
        )
        self.retention_task = RetentionTask(
            self.logs_repo, retention_days=config.telemetry.retention_days
        )

        self.pipeline = DnsPipeline(
            filter_engine=self.filter_engine,
            cache=self.cache,
            forwarder=self.forwarder,
            profiles=self.profiles,
            settings=PipelineSettings(
                blocking_mode=config.blocking.mode,
                blocked_ttl=config.blocking.ttl,
                custom_ipv4=config.blocking.custom_ipv4,
                custom_ipv6=config.blocking.custom_ipv6,
                optimistic_cache=config.cache.optimistic,
                optimistic_ttl=config.cache.optimistic_ttl,
            ),
            telemetry=self.telemetry_collector,
            refresher=self.refresher,
        )

        self.gateway = (
            GatewayFirewall(self.profiles.all) if config.gateway.enabled else None
        )
        self._list_sync_task: asyncio.Task[None] | None = None
        self.supervisor: TransportSupervisor | None = None
        self.metrics_server: MetricsServer | None = None
        self.api_server: Any | None = None

    def device_name(self, ip: str) -> str | None:
        """Name of the device or network profile that covers an address."""
        try:
            profile = self.profiles.match(ip)
        except ValueError:
            return None
        return profile.name if profile is not None else None

    async def blocked_categories(self) -> list[str]:
        saved = (await self.settings_repo.get_all()).get("blocked_categories", [])
        return [c for c in saved if c in CATEGORIES] if isinstance(saved, list) else []

    async def sync_blocklists(self, *, only_stale: bool = False) -> tuple[int, int]:
        """Download enabled lists, plus disabled ones assigned to a device."""
        assigned = {i for p in self.profiles.all() for i in p.extra_lists}
        max_age = self.config.storage.blocklist_refresh_hours * 3600
        synced = failed = 0
        for rec in await self.lists_repo.list_sources():
            src = rec.to_loader_source()
            if not (rec.enabled or rec.id in assigned):
                continue
            if only_stale and not self.blocklist_loader.is_stale(src, max_age):
                continue
            res = await self.blocklist_loader.download_source(src)
            synced += res.success
            failed += not res.success
            await self.lists_repo.update_sync_state(
                rec.id, etag=res.etag, last_modified=res.last_modified, last_error=res.error
            )
        if synced:
            await self.reload_rules_and_profiles()
        return synced, failed

    async def _list_sync_loop(self) -> None:
        while True:
            try:
                await self.sync_blocklists(only_stale=True)
            except Exception:
                logger.exception("Automatic blocklist sync failed")
            await asyncio.sleep(900)

    async def reload_rules_and_profiles(self) -> None:
        """Rebuild filter snapshot from cached blocklists + DB rules and reload profiles."""
        sources = [s.to_loader_source() for s in await self.lists_repo.list_sources()]
        user_rules = await self.rules_repo.get_user_rules_bundle()
        user_rules.deny_suffix.extend(category_domains(await self.blocked_categories()))
        counts = await self.blocklist_loader.rebuild_snapshot(sources, user_rules)
        for src_id, cnt in counts.items():
            await self.lists_repo.update_sync_state(src_id, domain_count=cnt)
        self.cache.clear()  # cached replies were CNAME-checked against the old rules
        BLOCKLIST_DOMAINS.set(self.filter_engine.snapshot.counts.total)
        self.profiles.reload(await self.clients_repo.to_matcher_profiles())
        logger.info(
            "Reloaded filter snapshot (%d rules) and client profiles",
            self.filter_engine.snapshot.counts.total,
        )

    async def reload_config(self) -> None:
        """Reload YAML config settings and filter snapshot on SIGHUP."""
        if self.config_path is not None:
            new_cfg = load_config(self.config_path)
            self.config = new_cfg
            self.pipeline.settings.blocking_mode = new_cfg.blocking.mode
            self.pipeline.settings.blocked_ttl = new_cfg.blocking.ttl
            self.pipeline.settings.custom_ipv4 = new_cfg.blocking.custom_ipv4
            self.pipeline.settings.custom_ipv6 = new_cfg.blocking.custom_ipv6
            self.pipeline.settings.optimistic_cache = new_cfg.cache.optimistic
            self.pipeline.settings.optimistic_ttl = new_cfg.cache.optimistic_ttl
        await self.reload_rules_and_profiles()

    async def apply_persisted_settings(self) -> None:
        """Apply runtime setting overrides saved via the Admin API."""
        saved = await self.settings_repo.get_all()
        if not saved:
            return
        ps = self.pipeline.settings
        if isinstance(saved.get("blocking_mode"), str):
            ps.blocking_mode = saved["blocking_mode"]
        if isinstance(saved.get("blocked_ttl"), int):
            ps.blocked_ttl = saved["blocked_ttl"]
        if isinstance(saved.get("custom_ipv4"), str):
            ps.custom_ipv4 = saved["custom_ipv4"]
        if isinstance(saved.get("custom_ipv6"), str):
            ps.custom_ipv6 = saved["custom_ipv6"]
        if isinstance(saved.get("optimistic_cache"), bool):
            ps.optimistic_cache = saved["optimistic_cache"]
            self.cache.optimistic = saved["optimistic_cache"]
        if isinstance(saved.get("optimistic_ttl"), int):
            ps.optimistic_ttl = saved["optimistic_ttl"]
        if isinstance(saved.get("privacy"), str):
            self.telemetry_collector.privacy = PrivacyLevel(saved["privacy"])
        if isinstance(saved.get("upstreams"), list) or isinstance(saved.get("upstream_strategy"), str):
            uris = (
                [str(u) for u in saved["upstreams"]]
                if isinstance(saved.get("upstreams"), list)
                else [c.uri for c in self.forwarder.clients]
            )
            strategy = (
                str(saved["upstream_strategy"])
                if isinstance(saved.get("upstream_strategy"), str)
                else self.forwarder.strategy.value
            )
            if uris:
                old_fwd = self.forwarder
                self.forwarder = UpstreamForwarder.from_uris(
                    uris, strategy=strategy, timeout_ms=self.config.upstreams.timeout_ms
                )
                self.pipeline.forwarder = self.forwarder
                await old_fwd.close()

    async def start(self) -> None:
        await self.db.open()
        await apply_migrations(self.db)
        await self.apply_persisted_settings()
        defaults = load_blocklist_defaults(self.config.storage.blocklists_config)
        if defaults:
            await self.lists_repo.seed_defaults(defaults)

        await self.reload_rules_and_profiles()

        self.telemetry_writer.start()
        self.retention_task.start()

        listeners: list[ManagedListener] = []
        udp_host, udp_port = parse_host_port(self.config.listen.udp_tcp)
        listeners.append(UdpDnsServer(udp_host, udp_port, self.pipeline))
        listeners.append(TcpDnsServer(udp_host, udp_port, self.pipeline))

        cert_path = Path(self.config.tls.cert)
        key_path = Path(self.config.tls.key)
        has_tls = await asyncio.to_thread(lambda: cert_path.exists() and key_path.exists())

        if self.config.listen.dot and has_tls:
            dot_host, dot_port = parse_host_port(self.config.listen.dot)
            tls_mgr = ReloadableTLSContext(cert_path, key_path)
            listeners.append(DoTDnsServer(dot_host, dot_port, self.pipeline, tls_mgr.get_context()))
        elif self.config.listen.dot:
            logger.warning("TLS cert/key missing (%s); skipping DoT listener", cert_path)

        if self.config.listen.doh and has_tls:
            doh_host, doh_port = parse_host_port(self.config.listen.doh)
            listeners.append(
                DoHDnsServer(
                    doh_host,
                    doh_port,
                    self.pipeline,
                    certfile=str(cert_path),
                    keyfile=str(key_path),
                )
            )
        elif self.config.listen.doh:
            logger.warning("TLS cert/key missing (%s); skipping DoH listener", cert_path)

        self.supervisor = TransportSupervisor(listeners)
        await self.supervisor.start_all()

        if self.config.api.metrics:
            m_host, m_port = parse_host_port(self.config.api.metrics)
            self.metrics_server = MetricsServer(m_host, m_port)
            await self.metrics_server.start()

        if self.config.api.listen:
            from nullroute.api.server import AdminApiServer

            api_host, api_port = parse_host_port(self.config.api.listen)
            self.api_server = AdminApiServer(api_host, api_port, self)
            await self.api_server.start()

        if self.gateway is not None:
            self.gateway.start()
        if self.config.storage.blocklist_refresh_hours:
            self._list_sync_task = asyncio.create_task(self._list_sync_loop())

    async def stop(self) -> None:
        if self._list_sync_task is not None:
            self._list_sync_task.cancel()
            await asyncio.gather(self._list_sync_task, return_exceptions=True)
        if self.gateway is not None:
            await self.gateway.stop()
        if self.api_server is not None:
            await self.api_server.stop()
        if self.metrics_server is not None:
            await self.metrics_server.stop()
        if self.supervisor is not None:
            await self.supervisor.stop_all()
        await self.refresher.shutdown()
        await self.forwarder.close()
        await self.retention_task.stop()
        await self.telemetry_writer.stop()
        await self.db.close()


async def run_app(config_path: Path | None = None) -> None:
    cfg = load_config(config_path)
    app = NullRouteApp(cfg, config_path=config_path)
    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()

    for sig in (signal.SIGINT, signal.SIGTERM):
        with contextlib.suppress(NotImplementedError):
            loop.add_signal_handler(sig, stop_event.set)

    register_reload_handler(loop, app.reload_config)

    await app.start()
    try:
        await stop_event.wait()
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass
    finally:
        await app.stop()
