"""Benchmark comparing ExactSet, SuffixSet, ReversedLabelTrie, and RegexSet."""

from __future__ import annotations

import argparse
import time
import tracemalloc

from nullroute.filtering import ExactSet, RegexSet, ReversedLabelTrie, SuffixSet


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark NullRoute domain matchers")
    parser.add_argument("--domains", type=int, default=100_000, help="Number of rules to load")
    parser.add_argument("--lookups", type=int, default=50_000, help="Number of lookups per matcher")
    args = parser.parse_args()

    rules = [f"ad{i}.tracker{i % 500}.example.net" for i in range(args.domains)]
    queries = [
        f"sub.ad{i % args.domains}.tracker{(i % args.domains) % 500}.example.net"
        if i % 2 == 0
        else f"clean{i}.wikipedia.org"
        for i in range(args.lookups)
    ]

    for label, builder in [
        ("ExactSet", lambda: ExactSet(rules)),
        ("SuffixSet (prod)", lambda: SuffixSet(rules)),
        ("ReversedLabelTrie", lambda: ReversedLabelTrie(rules)),
    ]:
        tracemalloc.start()
        t0 = time.perf_counter()
        matcher = builder()
        build_s = time.perf_counter() - t0
        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        t1 = time.perf_counter()
        hits = sum(1 for q in queries if matcher.match(q) is not None)
        lookup_s = time.perf_counter() - t1
        qps = args.lookups / max(lookup_s, 1e-9)
        print(
            f"{label:<20} build={build_s:.2f}s peak_mem={peak_bytes / (1024 * 1024):.1f} MiB "
            f"lookups={args.lookups} hits={hits} throughput={qps:,.0f} ops/s"
        )

    rx = RegexSet([r"^ad[0-9]+\.tracker", r"telemetry\.", r"doubleclick\.net$"])
    t1 = time.perf_counter()
    rx_hits = sum(1 for q in queries[:10_000] if rx.match(q) is not None)
    rx_s = time.perf_counter() - t1
    print(f"{'RegexSet (3 rules)':<20} lookups=10000 hits={rx_hits} throughput={10_000 / rx_s:,.0f} ops/s")


if __name__ == "__main__":
    main()
