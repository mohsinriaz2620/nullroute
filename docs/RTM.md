# Requirements Traceability Matrix (RTM)

| Requirement | Implementation | Verification |
|---|---|---|
| RFC 1035 Header, Name, Compression Safety (16 hops, loop, 255-octet, 01/10) | `src/nullroute/dnswire/header.py`, `name.py`, `errors.py` | `tests/unit/test_header.py`, `test_name.py`, `test_fuzz_wire.py` |
| Typed RDATA, EDNS(0) OPT, Truncation, TTL | `src/nullroute/dnswire/rdata.py`, `edns.py`, `message.py`, `ttl.py` | `tests/unit/test_message.py` |
| UDP / TCP / DoT / DoH (RFC 7766, 7858, 8484) | `src/nullroute/transport/udp.py`, `tcp.py`, `dot.py`, `doh.py` | `tests/integration/test_e2e_udp_tcp.py`, `test_e2e_dot_doh.py` |
| 4-Stage Filtering, SuffixSet, Trie, ReDoS Guard | `src/nullroute/filtering/*.py` | `tests/unit/test_filtering.py`, `benchmarks/bench_filtering.py` |
| Phase 2 CNAME Uncloaking + Allowlist Provenance | `src/nullroute/cname/inspector.py`, `pipeline/resolver.py` | `tests/unit/test_cname.py`, `tests/integration/test_e2e_cname.py` |
| Five Sinkhole Modes + HTTPS NODATA | `src/nullroute/sinkhole/synthesizer.py` | `tests/unit/test_sinkhole.py` |
| LRU, Negative SOA, Optimistic Single-Flight Cache | `src/nullroute/cache/*.py` | `tests/unit/test_cache.py`, `benchmarks/bench_cache.py` |
| Encrypted Upstreams, Failover & Race | `src/nullroute/upstream/*.py` | `tests/unit/test_upstream.py` |
| Non-blocking Telemetry, Privacy Masking, SQLite WAL | `src/nullroute/telemetry/*.py`, `storage/*.py` | `tests/unit/test_storage_telemetry.py` |
| Admin API Auth, CSRF, 429 Throttle, Diagnostics | `src/nullroute/api/*.py`, `api/routers/*.py` | `tests/unit/test_api.py` |
| React + TypeScript Dashboard & Packet Inspector | `frontend/src/**/*` | `frontend/src/tests/*.test.tsx` |
| Lab Testbed (Mininet, OSKen, netem, Grafana) | `testbed/**/*`, `deploy/**/*` | Lab runbook & Prometheus/Grafana stack |
