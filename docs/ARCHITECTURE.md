# NullRoute Architecture

## Query Lifecycle

```mermaid
flowchart LR
    C[Client: UDP / TCP / DoT / DoH] --> T[Transport Framing & ClientInfo]
    T --> P[dnswire.peek_question]
    P -->|WireError| FE[FORMERR]
    P --> PR[profiles.ProfileMatcher]
    PR --> PA{Paused?}
    PA -->|No| F[filtering.FilterEngine]
    PA -->|Yes| CA[cache.DnsCache]
    F -->|Blocked| S[sinkhole.synthesize_blocked_reply]
    F -->|Allowed| CA
    CA -->|Fresh Hit| TEL[telemetry.TelemetryCollector]
    CA -->|Stale Hit| OPT[cache.OptimisticRefresher]
    OPT --> TEL
    CA -->|Miss| UP[upstream.UpstreamForwarder]
    UP --> CN[cname.inspect_cnames]
    CN -->|Blocked| S
    CN -->|Permitted| PUT[cache.put]
    PUT --> TEL
    S --> TEL
    TEL --> R[Pack & Reply on Original Transport]
```

## Subsystems
- **Data Plane:** `dnswire`, `transport`, `pipeline`, `filtering`, `cname`, `sinkhole`, `profiles`, `cache`, `upstream`.
- **Observability & Storage:** `telemetry` (ring buffer, live stats, SSE, Prometheus `:9090`) and `storage` (SQLite WAL + migrations).
- **Control Plane:** `api` (FastAPI + Hypercorn on `:8080`, Argon2id sessions, CSRF, CSP), `cli` (`nullroutectl`), and `frontend` (React 18 + TypeScript SPA compiled into `src/nullroute/web/static`).
