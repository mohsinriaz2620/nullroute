"""Unit tests for the FastAPI Admin API: auth, rate limiting (429), CSRF, and routers."""

from pathlib import Path

import httpx

from nullroute.api import create_api_app
from nullroute.app import NullRouteApp
from nullroute.config import NullRouteConfig
from nullroute.dnswire import ARecord, Message, ResourceRecord, RRClass, RRType
from nullroute.storage import apply_migrations
from nullroute.upstream import UpstreamForwarder


class _StubUpstream:
    uri = "udp://127.0.0.1:5335"

    async def exchange(self, wire: bytes, timeout: float) -> bytes:
        q = Message.unpack(wire)
        return Message.make_response(
            q,
            answers=[
                ResourceRecord(
                    q.questions[0].qname, RRType.A, RRClass.IN, 120, ARecord("93.184.216.34")
                )
            ],
        ).pack()

    async def close(self) -> None:
        return None


async def _make_test_app(tmp_path: Path) -> NullRouteApp:
    cfg = NullRouteConfig()
    cfg.storage.db_path = str(tmp_path / "api_test.db")
    cfg.storage.blocklist_dir = str(tmp_path / "lists")
    cfg.storage.blocklists_config = str(tmp_path / "none.yaml")
    nullroute = NullRouteApp(cfg)
    nullroute.forwarder = UpstreamForwarder([_StubUpstream()])
    nullroute.pipeline.forwarder = nullroute.forwarder
    await nullroute.db.open()
    await apply_migrations(nullroute.db)
    await nullroute.reload_rules_and_profiles()
    return nullroute


async def test_api_auth_csrf_ratelimit_and_routers(tmp_path: Path) -> None:
    nullroute = await _make_test_app(tmp_path)
    api = create_api_app(nullroute)
    transport = httpx.ASGITransport(app=api)

    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8080") as client:
            # 1. Initial /api/me reports setup_required=True + security headers
            me = await client.get("/api/me")
            assert me.status_code == 200
            assert me.json()["setup_required"] is True
            assert me.headers["x-frame-options"] == "DENY"
            assert me.headers["x-content-type-options"] == "nosniff"
            assert "default-src 'self'" in me.headers["content-security-policy"]

            # Unauthenticated call rejected
            assert (await client.get("/api/stats/summary")).status_code == 401

            # 2. First-run setup creates admin & sets session cookie
            setup = await client.post(
                "/api/setup", json={"username": "admin", "password": "strongpassword123"}
            )
            assert setup.status_code == 200
            csrf = setup.json()["csrf_token"]

            # 3. State-changing cookie request without CSRF header returns 403
            no_csrf = await client.post(
                "/api/rules", json={"kind": "deny", "value": "ads.test"}
            )
            assert no_csrf.status_code == 403

            # 4. With CSRF header, create rule + test rule + diagnostics
            headers = {"X-CSRF-Token": csrf}
            add_rule = await client.post(
                "/api/rules",
                json={"kind": "deny", "value": "ads.test", "comment": "test"},
                headers=headers,
            )
            assert add_rule.status_code == 201
            rule_id = add_rule.json()["id"]

            tested = await client.post(
                "/api/rules/test", json={"domain": "sub.ads.test"}, headers=headers
            )
            assert tested.status_code == 200
            assert tested.json()["blocked"] is True

            diag = await client.post(
                "/api/diagnostics/query",
                json={"name": "sub.ads.test", "type": "A"},
                headers=headers,
            )
            assert diag.status_code == 200
            body = diag.json()
            assert body["action"] == "BLOCKED"
            assert body["header"]["qr"] == 1
            assert body["answers"][0]["data"] == "0.0.0.0"

            # Pause & resume
            p = await client.post("/api/pause", json={"minutes": 5}, headers=headers)
            assert p.status_code == 200 and p.json()["paused"] is True
            r = await client.delete("/api/pause", headers=headers)
            assert r.status_code == 200 and r.json()["paused"] is False

            # Clients CRUD
            c = await client.post(
                "/api/clients",
                json={"name": "Lab", "network": "10.0.0.0/24", "blocking_mode": "nxdomain"},
                headers=headers,
            )
            assert c.status_code == 201

            # Settings GET/PUT + verify persisted in SQLite
            s = await client.put(
                "/api/settings",
                json={"blocking_mode": "nxdomain", "blocked_ttl": 120},
                headers=headers,
            )
            assert s.status_code == 200
            assert s.json()["blocking_mode"] == "nxdomain"
            persisted = await nullroute.settings_repo.get_all()
            assert persisted["blocking_mode"] == "nxdomain"
            assert persisted["blocked_ttl"] == 120

            # Delete rule & logout
            assert (await client.delete(f"/api/rules/{rule_id}", headers=headers)).status_code == 200
            assert (await client.post("/api/logout", headers=headers)).status_code == 200

            # 5. Login throttling returns 429 on 5th failed attempt
            for i in range(4):
                fail = await client.post(
                    "/api/login", json={"username": "admin", "password": f"wrong-{i}"}
                )
                assert fail.status_code == 401
            throttled = await client.post(
                "/api/login", json={"username": "admin", "password": "wrong-5"}
            )
            assert throttled.status_code == 429
    finally:
        await nullroute.db.close()
