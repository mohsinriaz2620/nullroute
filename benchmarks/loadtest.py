"""Asyncio UDP/TCP DNS load generator recording QPS and latency percentiles (NFR-01/NFR-03)."""

from __future__ import annotations

import argparse
import asyncio
import statistics
import time

from nullroute.dnswire import Header, Message, Question, RRType
from nullroute.upstream import PlainUpstreamClient


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, int(len(sorted_vals) * pct / 100.0))
    return sorted_vals[idx]


async def run_load(
    host: str,
    port: int,
    *,
    total: int,
    concurrency: int,
    tcp: bool,
    domain: str,
) -> None:
    client = PlainUpstreamClient(host, port, tcp_only=tcp)
    sem = asyncio.Semaphore(concurrency)
    latencies: list[float] = []
    errors = 0

    async def one(i: int) -> None:
        nonlocal errors
        wire = Message(
            header=Header.build(id=i & 0xFFFF, rd=1, qdcount=1),
            questions=[Question(domain, RRType.A)],
        ).pack()
        async with sem:
            t0 = time.perf_counter()
            try:
                await client.exchange(wire, timeout=2.0)
                latencies.append((time.perf_counter() - t0) * 1000.0)
            except Exception:
                errors += 1

    start = time.perf_counter()
    await asyncio.gather(*(one(i) for i in range(total)))
    elapsed = time.perf_counter() - start
    latencies.sort()

    print(f"Target: {'tcp' if tcp else 'udp'}://{host}:{port} ({domain})")
    print(f"Queries: {total} | Errors: {errors} | Elapsed: {elapsed:.2f}s | QPS: {total / elapsed:,.1f}")
    if latencies:
        print(
            f"Latency (ms): avg={statistics.mean(latencies):.2f} "
            f"p50={_percentile(latencies, 50):.2f} "
            f"p95={_percentile(latencies, 95):.2f} "
            f"p99={_percentile(latencies, 99):.2f}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="NullRoute UDP/TCP load generator")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5353)
    parser.add_argument("--total", type=int, default=2000)
    parser.add_argument("--concurrency", type=int, default=64)
    parser.add_argument("--tcp", action="store_true")
    parser.add_argument("--domain", default="example.com")
    args = parser.parse_args()
    asyncio.run(
        run_load(
            args.host,
            args.port,
            total=args.total,
            concurrency=args.concurrency,
            tcp=args.tcp,
            domain=args.domain,
        )
    )


if __name__ == "__main__":
    main()
