.PHONY: install lock lint format typecheck check test test-fast test-integration build health api ui run kpi

PYTHON ?= python3
WAVE ?= 1
PROFILE ?= rescore

install:
	$(PYTHON) -m pip install -r requirements-dev.txt

# Generate locks with Python 3.11; the dev input constrains the runtime lock.
lock:
	$(PYTHON) -m piptools compile requirements.in -o requirements.txt --resolver=backtracking
	$(PYTHON) -m piptools compile requirements-dev.in -o requirements-dev.txt --resolver=backtracking

lint:
	$(PYTHON) -m ruff check cold_chain tests scripts evals
	$(PYTHON) -m ruff format --check cold_chain tests scripts evals

format:
	$(PYTHON) -m ruff check --fix cold_chain tests scripts evals
	$(PYTHON) -m ruff format cold_chain tests scripts evals

typecheck:
	$(PYTHON) -m mypy cold_chain/config.py cold_chain/ports.py cold_chain/adapters/fakes.py --ignore-missing-imports --follow-imports=skip

test-fast:
	$(PYTHON) -m pytest tests -q --ignore=tests/integration -m "not integration"

test-integration:
	$(PYTHON) -m pytest tests/integration -v -m integration

test: test-fast test-integration
check: lint typecheck test-fast

build:
	docker build -t cold-chain-pipeline:local .

health:
	$(PYTHON) -m cold_chain.runner health

api:
	$(PYTHON) -m uvicorn cold_chain.api.app:create_app --factory --host 127.0.0.1 --port 8080 --reload

ui:
	cd frontend && npm run dev

run:
	$(PYTHON) scripts/local_run.py run --wave $(WAVE) --profile $(PROFILE)

kpi:
	$(PYTHON) scripts/kpi_dashboard.py --wave $(WAVE)
