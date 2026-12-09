# NullRoute Software Requirements Specification (SRS)

## 1. Scope
NullRoute is a custom RFC 1035 DNS sinkhole implemented in Python 3.12 (`asyncio`) with a React 18 + TypeScript administration dashboard. It provides four ingress transports (UDP/53, TCP/53, DoT/853, DoH/443), a zero-dependency hand-written DNS wire parser (`nullroute.dnswire`), 4-stage domain filtering, Phase 2 CNAME uncloaking, LRU/negative/optimistic caching, SQLite WAL telemetry, and Prometheus observability.

## 2. Functional Requirements Summary
- **FR-01 – FR-05 (Wire Engine):** Pack/unpack RFC 1035 headers, questions, RRs (`A`, `AAAA`, `CNAME`, `NS`, `PTR`, `MX`, `SOA`, `TXT`, opaque RFC 3597), EDNS(0) `OPT`, and compression pointers with 16-hop limit, bounds checks, 255-octet ceiling, and reserved prefix (`01`/`10`) rejection.
- **FR-06 – FR-09 (Transports):** Serve UDP/53 (with truncation + `TC=1`), TCP/53 (2-byte framing, RFC 7766), DoT/853 (TLS 1.2+/1.3, RFC 7858), and DoH/443 (`/dns-query` GET/POST, HTTP 200 on NXDOMAIN/SERVFAIL, RFC 8484 over HTTP/2 via Hypercorn).
- **FR-10 – FR-13 (Filtering & Sinkhole):** Evaluate allowlist -> exact denylist -> suffix denylist -> ReDoS-guarded regex; support `null`, `nxdomain`, `refused`, `nodata`, and `custom` blocking modes; inspect CNAME chains with allowlist provenance.
- **FR-14 – FR-16 (Caching & Upstreams):** Bounded LRU cache with TTL decrement, SOA negative caching, optimistic stale serving with single-flight background refresh, and failover/race encrypted upstreams.
- **FR-17 – FR-20 (Control Plane & Telemetry):** Non-blocking ring buffer batched into SQLite WAL, 3 privacy levels, Argon2id session auth + CSRF + 5/min login throttling (HTTP 429), SSE live stream, Packet Inspector diagnostics, and `nullroutectl` CLI.

## 3. Non-Functional Targets (Python Re-Baselines)
- **NFR-01 / NFR-03 (Throughput & Latency):** Measure with `benchmarks/loadtest.py` and replace design targets with measured lab numbers before submission.
- **NFR-02 (Memory):** Re-baselined for Python 3.12 (`SuffixSet` production matcher; typical 150–250 MiB for 500k domains). Measure via `benchmarks/bench_filtering.py`.
- **NFR-06 (Resilience):** Blocklist download/parse errors retain the active immutable `FilterSnapshot`.
- **NFR-09 (Packaging):** Delivered as a multi-stage Docker image (`deploy/docker/Dockerfile`) and `pip`-installable wheel (`pyproject.toml`).
