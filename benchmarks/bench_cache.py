"""Benchmark for DnsCache LRU insertion, lookup, and wire ID materialization."""

from __future__ import annotations

import time

from nullroute.cache import DnsCache
from nullroute.dnswire import ARecord, Header, Message, Question, ResourceRecord, RRClass, RRType


def main() -> None:
    cache = DnsCache(max_entries=100_000, optimistic=True)
    n_keys = 10_000
    n_lookups = 100_000

    sample_wire = Message(
        header=Header.build(id=1, qr=1, rd=1, ra=1, qdcount=1, ancount=1),
        questions=[Question("example.com", RRType.A)],
        answers=[ResourceRecord("example.com", RRType.A, RRClass.IN, 300, ARecord("93.184.216.34"))],
    ).pack()

    keys = [DnsCache.make_key(f"host{i}.example.com", RRType.A, RRClass.IN) for i in range(n_keys)]

    t0 = time.perf_counter()
    for k in keys:
        cache.put(k, sample_wire, 300)
    put_s = time.perf_counter() - t0

    t1 = time.perf_counter()
    hits = 0
    for i in range(n_lookups):
        entry, _ = cache.get(keys[i % n_keys])
        if entry is not None:
            _ = entry.materialize(i & 0xFFFF)
            hits += 1
    get_s = time.perf_counter() - t1

    print(f"DnsCache put {n_keys} entries in {put_s:.3f}s ({n_keys / put_s:,.0f} puts/s)")
    print(f"DnsCache hit+materialize {hits} ops in {get_s:.3f}s ({hits / get_s:,.0f} ops/s)")


if __name__ == "__main__":
    main()
