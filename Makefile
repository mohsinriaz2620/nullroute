.PHONY: demo install run test fuzz bench lint typecheck frontend docker certs

PYTHON ?= python
VENV_PY ?= .venv/bin/python

install:
	$(PYTHON) -m pip install -e ".[dev]"

demo:
	$(VENV_PY) -m nullroute --config configs/nullroute.local.yaml

run:
	$(PYTHON) -m nullroute --config configs/nullroute.dev.yaml

test:
	pytest tests/unit tests/integration
	cd frontend && npm test -- --run

fuzz:
	pytest tests/unit/test_fuzz_wire.py --hypothesis-seed=0

bench:
	$(PYTHON) benchmarks/bench_filtering.py
	$(PYTHON) benchmarks/bench_cache.py

lint:
	ruff check src tests benchmarks
	mypy src/nullroute
	cd frontend && npm run lint && npx tsc --noEmit

typecheck:
	mypy src/nullroute

frontend:
	cd frontend && npm run build

docker:
	docker build -f deploy/docker/Dockerfile -t nullroute:latest .

certs:
	bash scripts/gen-certs.sh
