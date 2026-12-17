# NullRoute

Custom RFC 1035 DNS Sinkhole with UDP/TCP/DoT/DoH transports, CNAME uncloaking, SQLite WAL telemetry, Prometheus metrics, `nullroutectl` CLI, and a React + TypeScript administration dashboard (NUST SEECS EE-347 Computer Networks).

## Quick demo (macOS)

```bash
make demo                  # real DNS port 53, dashboard on http://127.0.0.1:8080
./scripts/mac_dns.sh on    # Chrome now uses NullRoute; run `off` before stopping it
```

Full walkthrough, features and Q&A: [docs/DEMO_GUIDE.md](docs/DEMO_GUIDE.md)

## Daily Development Commands

```bash
# Backend setup
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"

# Run daemon on unprivileged dev ports (UDP/TCP 5353, API 8080, Metrics 9090)
python -m nullroute --config configs/nullroute.dev.yaml

# Frontend dev server (proxies /api & SSE to 127.0.0.1:8080)
cd frontend && npm install && npm run dev

# Build React SPA into src/nullroute/web/static (served by FastAPI)
cd frontend && npm run build

# Tests, linting, and benchmarks
pytest tests/unit tests/integration
ruff check src tests benchmarks
mypy src/nullroute
cd frontend && npm test && npm run lint && npx tsc --noEmit
python benchmarks/bench_filtering.py
python benchmarks/bench_cache.py
```

## Documentation
- [docs/SRS.md](docs/SRS.md)
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [docs/RTM.md](docs/RTM.md)
