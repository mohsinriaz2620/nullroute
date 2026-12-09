"""Tests for SQLite storage migrations, repositories, privacy masking, and telemetry writer."""

from pathlib import Path

from nullroute.config import load_config
from nullroute.dnswire import Rcode, RRType
from nullroute.pipeline import Action, Decision
from nullroute.profiles import ProfileMatcher
from nullroute.storage import (
    ClientsRepo,
    Database,
    ListsRepo,
    LogsRepo,
    RetentionTask,
    RulesRepo,
    UsersRepo,
    apply_migrations,
)
from nullroute.telemetry import (
    LiveStats,
    PrivacyLevel,
    TelemetryCollector,
    TelemetryRingBuffer,
    TelemetryWriter,
    mask_client_ip,
)


def test_privacy_masking() -> None:
    assert mask_client_ip("192.168.42.17", PrivacyLevel.FULL) == "192.168.42.17"
    assert mask_client_ip("192.168.42.17", PrivacyLevel.ANONYMIZED) == "192.168.42.0"
    assert mask_client_ip("2001:db8:abcd:12::5", PrivacyLevel.ANONYMIZED) == "2001:db8:abcd::"
    assert mask_client_ip("192.168.42.17", PrivacyLevel.COUNTERS) == "0.0.0.0"


async def test_storage_repos_and_telemetry_flush(tmp_path: Path) -> None:
    db = Database(tmp_path / "test.db")
    await db.open()
    try:
        applied = await apply_migrations(db)
        assert "001_init.sql" in applied
        assert "002_indexes.sql" in applied
        # Idempotent second run
        assert await apply_migrations(db) == []

        rules_repo = RulesRepo(db)
        await rules_repo.add_rule(kind="allow", value="good.example.com")
        await rules_repo.add_rule(kind="deny", value="ads.example.com")
        await rules_repo.add_rule(kind="regex", value=r"^ad-[0-9]+\.test$")
        bundle = await rules_repo.get_user_rules_bundle()
        assert bundle.allow_suffix == ["good.example.com"]
        assert bundle.deny_suffix == ["ads.example.com"]
        assert len(bundle.regex_patterns) == 1

        lists_repo = ListsRepo(db)
        src = await lists_repo.add_source(name="TestList", url="https://example.invalid/hosts.txt")
        assert src.name == "TestList"

        clients_repo = ClientsRepo(db)
        await clients_repo.add_profile(name="Kids", network="10.0.50.0/24", blocking_mode="nxdomain")
        await clients_repo.add_profile(name="Tablet", network="10.0.50.12/32", blocking_mode="refused")
        matcher = ProfileMatcher(await clients_repo.to_matcher_profiles())
        matched = matcher.match("10.0.50.12")
        assert matched is not None and matched.name == "Tablet"
        matched_subnet = matcher.match("10.0.50.99")
        assert matched_subnet is not None and matched_subnet.name == "Kids"

        users_repo = UsersRepo(db)
        uid = await users_repo.create_user("admin", "s3cr3t-password!")
        assert await users_repo.verify_credentials("admin", "s3cr3t-password!") == uid
        assert await users_repo.verify_credentials("admin", "wrong") is None
        tok, csrf = await users_repo.create_session(uid)
        sess = await users_repo.get_session(tok)
        assert sess is not None and sess.csrf_token == csrf

        logs_repo = LogsRepo(db)
        rb = TelemetryRingBuffer()
        stats = LiveStats()
        collector = TelemetryCollector(ringbuffer=rb, stats=stats, privacy=PrivacyLevel.ANONYMIZED)
        collector.record_decision(
            Decision(
                action=Action.BLOCKED,
                reason="filter:deny_suffix",
                qname="ads.example.com",
                qtype=RRType.A,
                rcode=Rcode.NOERROR,
                client_ip="192.168.1.99",
                transport="udp",
                matched_rule="ads.example.com",
                total_ms=0.45,
            )
        )
        writer = TelemetryWriter(rb, logs_repo)
        flushed = await writer.flush_once()
        assert flushed == 1
        items, total = await logs_repo.query_logs(q="ads.example")
        assert total == 1
        assert items[0]["client_ip"] == "192.168.1.0"

        retention = RetentionTask(logs_repo, retention_days=7)
        assert await retention.prune_once() == 0
    finally:
        await db.close()


def test_load_dev_config() -> None:
    cfg = load_config("configs/nullroute.dev.yaml")
    assert cfg.listen.udp_tcp == "127.0.0.1:5353"
    assert cfg.api.listen == "127.0.0.1:8080"
