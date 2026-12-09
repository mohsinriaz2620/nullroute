"""Unit tests for LRU cache, TTL decrement, negative SOA caching, and optimistic single-flight."""

import asyncio
import time

from nullroute.cache import DnsCache, OptimisticRefresher, extract_negative_ttl
from nullroute.dnswire import (
    ARecord,
    Header,
    Message,
    Question,
    Rcode,
    ResourceRecord,
    RRClass,
    RRType,
    SOARecord,
)


def _sample_reply(qname: str = "example.com", ttl: int = 60) -> bytes:
    msg = Message(
        header=Header.build(id=0x0001, qr=1, rd=1, ra=1, qdcount=1, ancount=1),
        questions=[Question(qname, RRType.A)],
        answers=[ResourceRecord(qname, RRType.A, RRClass.IN, ttl, ARecord("93.184.216.34"))],
    )
    return msg.pack()


def test_lru_eviction_and_ttl_decrement() -> None:
    cache = DnsCache(max_entries=2, optimistic=False)
    k1 = DnsCache.make_key("One.Test", RRType.A, RRClass.IN)
    k2 = DnsCache.make_key("two.test", RRType.A, RRClass.IN)
    k3 = DnsCache.make_key("three.test", RRType.A, RRClass.IN)

    now = 100.0
    cache.put(k1, _sample_reply("one.test", 60), 60, now=now)
    cache.put(k2, _sample_reply("two.test", 60), 60, now=now)

    # Touch k1 so k2 becomes least-recently-used
    entry, stale = cache.get(k1, now=now + 10.0)
    assert entry is not None and not stale
    wire = entry.materialize(0xABCD, now=now + 10.0)
    decoded = Message.unpack(wire)
    assert decoded.header.id == 0xABCD
    assert decoded.answers[0].ttl == 50

    # Adding k3 evicts k2
    cache.put(k3, _sample_reply("three.test", 60), 60, now=now + 10.0)
    assert cache.get(k2, now=now + 10.0)[0] is None
    assert cache.get(k1, now=now + 10.0)[0] is not None


def test_optimistic_stale_hit_and_single_flight() -> None:
    cache = DnsCache(max_entries=10, optimistic=True)
    key = DnsCache.make_key("stale.test", RRType.A, RRClass.IN)
    t0 = time.monotonic() - 100.0
    cache.put(key, _sample_reply("stale.test", 30), 30, now=t0)

    entry, is_stale = cache.get(key)
    assert entry is not None
    assert is_stale is True
    wire = entry.materialize(0x5555, optimistic_ttl=30)
    decoded = Message.unpack(wire)
    assert decoded.answers[0].ttl == 30


async def test_optimistic_refresher_deduplicates() -> None:
    refresher = OptimisticRefresher()
    key = DnsCache.make_key("dup.test", RRType.A, RRClass.IN)
    calls = 0

    async def job() -> None:
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.05)

    assert refresher.trigger(key, job) is True
    assert refresher.trigger(key, job) is False
    await asyncio.sleep(0.08)
    assert calls == 1
    assert refresher.inflight_count == 0


def test_negative_soa_ttl_extraction() -> None:
    msg = Message(
        header=Header.build(id=1, qr=1, rcode=Rcode.NXDOMAIN, qdcount=1, nscount=1),
        questions=[Question("missing.example", RRType.A)],
        authorities=[
            ResourceRecord(
                "example",
                RRType.SOA,
                RRClass.IN,
                900,
                SOARecord("ns1.example", "host.example", 1, 7200, 900, 1209600, 120),
            )
        ],
    )
    assert extract_negative_ttl(msg) == 120
