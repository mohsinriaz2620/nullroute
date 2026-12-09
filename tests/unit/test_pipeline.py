"""Unit tests for the full DnsPipeline resolution lifecycle."""

import time

from nullroute.cache import DnsCache
from nullroute.dnswire import (
    ARecord,
    Header,
    Message,
    NameRecord,
    Question,
    Rcode,
    ResourceRecord,
    RRClass,
    RRType,
)
from nullroute.filtering import FilterEngine, SuffixSet, build_snapshot
from nullroute.pipeline import Action, DnsPipeline
from nullroute.profiles import ClientProfile, ProfileMatcher
from nullroute.transport import ClientInfo
from nullroute.upstream import UpstreamForwarder


class _MockUpstream:
    def __init__(self, handler) -> None:
        self.uri = "udp://127.0.0.1:5335"
        self._handler = handler
        self.calls = 0

    async def exchange(self, wire: bytes, timeout: float) -> bytes:
        self.calls += 1
        return self._handler(Message.unpack(wire)).pack()

    async def close(self) -> None:
        return None


def _make_query(qname: str, qid: int = 0x1001, qtype: int = RRType.A) -> bytes:
    return Message(
        header=Header.build(id=qid, rd=1, qdcount=1),
        questions=[Question(qname=qname, qtype=qtype)],
    ).pack()


async def test_pipeline_block_allow_cache_and_cname() -> None:
    snap = build_snapshot(
        allow_exact={"allowed-cloak.example"},
        deny_suffix={"ads.test", "tracker.net"},
    )
    engine = FilterEngine(snap)
    cache = DnsCache(max_entries=100, optimistic=True)

    def reply_fn(q: Message) -> Message:
        qname = q.questions[0].qname
        if qname in ("cloaked.example", "allowed-cloak.example"):
            return Message.make_response(
                q,
                answers=[
                    ResourceRecord(qname, RRType.CNAME, RRClass.IN, 120, NameRecord("sub.tracker.net")),
                    ResourceRecord("sub.tracker.net", RRType.A, RRClass.IN, 60, ARecord("198.51.100.1")),
                ],
            )
        return Message.make_response(
            q,
            answers=[ResourceRecord(qname, RRType.A, RRClass.IN, 60, ARecord("93.184.216.34"))],
        )

    mock_up = _MockUpstream(reply_fn)
    pipeline = DnsPipeline(
        filter_engine=engine,
        cache=cache,
        forwarder=UpstreamForwarder([mock_up]),
    )
    client = ClientInfo(ip="192.168.1.50", transport="udp")

    # 1. Blocked directly
    d_block = await pipeline.resolve_with_trace("banner.ads.test")
    assert d_block.action == Action.BLOCKED
    assert d_block.reply_message is not None
    assert d_block.reply_message.answers[0].rdata == ARecord("0.0.0.0")
    assert mock_up.calls == 0

    # 2. Allowed + cached on second query
    r1 = await pipeline.handle(_make_query("example.com", qid=11), client)
    assert r1 is not None and Message.unpack(r1).answers[0].rdata == ARecord("93.184.216.34")
    assert mock_up.calls == 1

    r2 = await pipeline.handle(_make_query("example.com", qid=22), client)
    assert r2 is not None and Message.unpack(r2).header.id == 22
    assert mock_up.calls == 1  # served from cache

    # 3. CNAME cloaked domain blocked in Phase 2
    d_cname = await pipeline.resolve_with_trace("cloaked.example")
    assert d_cname.action == Action.BLOCKED_CNAME
    assert d_cname.matched_rule == "tracker.net"

    # 4. Allowlisted domain skips CNAME blocking (allowlist provenance)
    d_allow_cname = await pipeline.resolve_with_trace("allowed-cloak.example")
    assert d_allow_cname.action == Action.ALLOWED

    # 5. Pause bypasses blocking
    pipeline.pause(5)
    d_paused = await pipeline.resolve_with_trace("banner.ads.test", skip_cache=True)
    assert d_paused.action == Action.ALLOWED
    pipeline.resume()

    # 6. Malformed wire returns FORMERR
    bad_reply = await pipeline.handle(b"\x12\x34" + b"\x00" * 10 + b"\xc0\x0c", client)
    assert bad_reply is not None
    assert Message.unpack(bad_reply).header.rcode == Rcode.FORMERR
    assert time.monotonic() > 0


async def test_pipeline_profile_extra_lists() -> None:
    import ipaddress

    snap = build_snapshot(extra_list_sets={99: SuffixSet(["social.example"])})
    engine = FilterEngine(snap)
    profiles = ProfileMatcher(
        [
            ClientProfile(
                id=1,
                name="Kids",
                network=ipaddress.ip_network("10.0.50.0/24"),
                blocking_mode="nxdomain",
                extra_lists=(99,),
            )
        ]
    )
    mock_up = _MockUpstream(
        lambda q: Message.make_response(
            q,
            answers=[
                ResourceRecord(q.questions[0].qname, RRType.A, RRClass.IN, 60, ARecord("93.184.216.34"))
            ],
        )
    )
    pipeline = DnsPipeline(
        filter_engine=engine,
        cache=DnsCache(),
        forwarder=UpstreamForwarder([mock_up]),
        profiles=profiles,
    )

    # Normal client is allowed
    d_ok = await pipeline.resolve_with_trace("app.social.example", client_ip="192.168.1.10")
    assert d_ok.action == Action.ALLOWED

    # Kids subnet profile blocks via extra_lists with NXDOMAIN
    d_kids = await pipeline.resolve_with_trace("app.social.example", client_ip="10.0.50.20")
    assert d_kids.action == Action.BLOCKED
    assert d_kids.rcode == Rcode.NXDOMAIN
    assert d_kids.list_id == 99
