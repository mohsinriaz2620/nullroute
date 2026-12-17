"""Device policies, schedules, threat detection, cache isolation, and their API."""

import ipaddress
import random
from datetime import datetime
from pathlib import Path

import httpx
from test_api import _make_test_app
from test_pipeline import _MockUpstream

from nullroute.api import create_api_app
from nullroute.cache import DnsCache
from nullroute.dnswire import Message, NameRecord, Rcode, ResourceRecord, RRClass, RRType
from nullroute.filtering import FilterEngine, SuffixSet, build_snapshot
from nullroute.gateway import GatewayFirewall
from nullroute.gateway.firewall import build_script
from nullroute.pipeline import Action, DnsPipeline
from nullroute.profiles import ClientProfile, DevicePolicy, ProfileMatcher, Schedule
from nullroute.threats import ThreatDetector
from nullroute.upstream import UpstreamForwarder

MON_23 = datetime(2026, 12, 14, 23, 0)
TUE_06 = datetime(2026, 12, 15, 6, 0)
TUE_12 = datetime(2026, 12, 15, 12, 0)
TUE_23 = datetime(2026, 12, 15, 23, 0)


def test_schedule_crosses_midnight() -> None:
    night = Schedule(days=(0,), start="22:00", end="07:00")
    assert night.is_active(MON_23)
    assert night.is_active(TUE_06)
    assert not night.is_active(TUE_12)
    assert not night.is_active(TUE_23)


def test_device_policy_modes() -> None:
    kids = DevicePolicy(categories=("youtube",), block_domains=("games.test",), allow_domains=("ok.games.test",))
    assert kids.check("www.youtube.com").blocked  # type: ignore[union-attr]
    assert kids.check("x.games.test").blocked  # type: ignore[union-attr]
    assert kids.check("ok.games.test").allowlisted  # type: ignore[union-attr]
    assert kids.check("example.com") is None

    exam = DevicePolicy(allow_only=True, allow_domains=("lms.test",))
    assert not exam.check("www.lms.test").blocked  # type: ignore[union-attr]
    assert exam.check("example.com").blocked  # type: ignore[union-attr]

    homework = DevicePolicy(
        categories=("social",), schedule=Schedule((1,), "09:00", "15:00", action="rules")
    )
    assert homework.check("instagram.com", TUE_12).blocked  # type: ignore[union-attr]
    assert homework.check("instagram.com", TUE_23) is None
    assert not homework.internet_off(TUE_12)


def _cloaked_pipeline(profiles: ProfileMatcher, **snap: object) -> DnsPipeline:
    def reply(q: Message) -> Message:
        name = q.questions[0].qname
        return Message.make_response(
            q, answers=[ResourceRecord(name, RRType.CNAME, RRClass.IN, 120, NameRecord("x.tracker.net"))]
        )

    return DnsPipeline(
        filter_engine=FilterEngine(build_snapshot(**snap)),  # type: ignore[arg-type]
        cache=DnsCache(),
        forwarder=UpstreamForwarder([_MockUpstream(reply)]),
        profiles=profiles,
    )


async def test_paused_reply_does_not_bypass_cname_check_later() -> None:
    pipe = _cloaked_pipeline(ProfileMatcher(), deny_suffix={"tracker.net"})
    pipe.pause(5)
    assert (await pipe.resolve_with_trace("cloaked.test")).action == Action.ALLOWED
    pipe.resume()
    assert (await pipe.resolve_with_trace("cloaked.test")).action == Action.BLOCKED_CNAME


async def test_cached_reply_is_rechecked_for_device_lists() -> None:
    profiles = ProfileMatcher(
        [ClientProfile(1, "Kid", ipaddress.ip_network("10.0.0.5/32"), extra_lists=(9,))]
    )
    pipe = _cloaked_pipeline(profiles, extra_list_sets={9: SuffixSet(["tracker.net"])})
    assert (await pipe.resolve_with_trace("cloaked.test", client_ip="10.0.0.1")).action == Action.ALLOWED
    assert (await pipe.resolve_with_trace("cloaked.test", client_ip="10.0.0.1")).action == Action.CACHED
    assert (await pipe.resolve_with_trace("cloaked.test", client_ip="10.0.0.5")).action == Action.BLOCKED_CNAME


async def test_canary_returns_nxdomain() -> None:
    d = await _cloaked_pipeline(ProfileMatcher()).resolve_with_trace("use-application-dns.net")
    assert (d.action, d.rcode) == (Action.BLOCKED, Rcode.NXDOMAIN)


def _observe(names: list[str], rcode: int) -> list[str]:
    det = ThreatDetector()
    return [
        t.kind
        for i, n in enumerate(names)
        for t in det.observe("10.0.0.5", n, rcode, blocked=False, now=1000.0 + i * 0.1)
    ]


def test_threat_detector_alerts_once_and_ignores_normal_traffic() -> None:
    rng = random.Random(1)
    tunnel = ["".join(rng.choices("abcdefghijklmnopqrstuvwxyz234567", k=45)) + ".evil.test" for _ in range(30)]
    dga = ["".join(rng.choices("bcdfghjklmnpqrstvwxz", k=14)) + ".test" for _ in range(20)]
    assert _observe(tunnel, Rcode.NXDOMAIN) == ["tunnelling"]
    assert _observe(dga, Rcode.NXDOMAIN) == ["dga"]
    assert _observe(["cloudflare-dns.com"] * 3, Rcode.NOERROR) == ["bypass"]

    normal = ["www.google.com", "fonts.gstatic.com", "stackoverflow.com", "student.nust.edu.pk"] * 50
    chrome_probes = ["".join(rng.choices("bcdfghjklmnpqrstvwxz", k=12)) for _ in range(30)]
    cdn = [f"rr{i}---sn-{'abcdefghijklmnop'}{i}xq7k2m9z4w8.googlevideo.com" for i in range(40)]
    assert _observe(normal + cdn, Rcode.NOERROR) == []
    assert _observe(chrome_probes, Rcode.NXDOMAIN) == []


def test_gateway_script_tracks_switched_off_devices() -> None:
    profiles = ProfileMatcher(
        [
            ClientProfile(1, "Off", ipaddress.ip_network("10.0.0.5/32"), policy=DevicePolicy(block_all=True)),
            ClientProfile(2, "Off6", ipaddress.ip_network("fd00::5/128"), policy=DevicePolicy(block_all=True)),
            ClientProfile(3, "On", ipaddress.ip_network("10.0.0.6/32")),
        ]
    )
    want = GatewayFirewall(profiles.all).desired()
    assert want == {"10.0.0.5/32", "fd00::5/128"}
    script = build_script("nullroute_gw", want)
    assert "add element inet nullroute_gw blocked4 { 10.0.0.5/32 }" in script
    assert "add element inet nullroute_gw blocked6 { fd00::5/128 }" in script
    assert "add element" not in build_script("nullroute_gw", set())


async def test_controls_api(tmp_path: Path) -> None:
    app = await _make_test_app(tmp_path)
    transport = httpx.ASGITransport(app=create_api_app(app))
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as http:
            for path in ("/api/devices", "/api/categories", "/api/threats"):
                assert (await http.get(path)).status_code == 401
            setup = await http.post("/api/setup", json={"username": "admin", "password": "strongpassword123"})
            http.headers["X-CSRF-Token"] = setup.json()["csrf_token"]

            assert (await http.put("/api/categories", json={"enabled": ["nope"]})).status_code == 422
            assert (await http.put("/api/categories", json={"enabled": ["tiktok"]})).status_code == 200
            assert app.filter_engine.check("www.tiktok.com").blocked

            bad = {"name": "X", "network": "10.0.0.9", "policy": {"block_domains": ["not a domain"]}}
            assert (await http.post("/api/clients", json=bad)).status_code == 422
            made = await http.post(
                "/api/clients",
                json={
                    "name": "Ali laptop",
                    "network": "10.0.0.5",
                    "policy": {"block_domains": ["https://www.example.com/page?x=1"]},
                },
            )
            assert made.json()["policy"]["block_domains"] == ["example.com"]
            blocked = await app.pipeline.resolve_with_trace("example.com", client_ip="10.0.0.5")
            assert blocked.action == Action.BLOCKED
            other = await app.pipeline.resolve_with_trace("example.com", client_ip="10.0.0.6")
            assert other.action == Action.ALLOWED

            app.telemetry_collector.privacy = app.telemetry_collector.privacy.FULL
            app.telemetry_collector.record_decision(blocked)
            assert app.stats.recent_events()[0]["client_name"] == "Ali laptop"
            await app.telemetry_writer.flush_once()
            device = (await http.get("/api/devices")).json()[0]
            assert (device["ip"], device["name"], device["blocked"]) == ("10.0.0.5", "Ali laptop", 1)

            off = await http.patch(
                f"/api/clients/{made.json()['id']}", json={"policy": {"block_all": True}}
            )
            assert off.status_code == 200
            assert (await http.get("/api/clients")).json()[0]["internet_off"] is True
            assert (await http.delete("/api/threats")).status_code == 200
    finally:
        await app.db.close()
