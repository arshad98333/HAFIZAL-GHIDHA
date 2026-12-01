# Local development

Use Python 3.11 or 3.12 and Node.js 20. Clone the repository and run commands from its root.

## Setup

```sh
python -m venv .venv
```

Activate with `source .venv/bin/activate` on Linux/macOS or `.\.venv\Scripts\Activate.ps1` in PowerShell. If Windows blocks activation, call `.\.venv\Scripts\python.exe` in place of `python`; no execution-policy change is needed.

```sh
python -m pip install -r requirements-dev.txt
```

Copy `.env.example` to `.env`. Simulation uses the bundled rules without MongoDB or a model key. For advisory features, configure MongoDB, a model provider and access credentials. Allow `http://localhost:5173` in `API_CORS_ORIGINS` for the frontend. See [Auth0](AUTH0.md) for human and machine access.

## Start the app

```sh
python -m uvicorn cold_chain.api.app:create_app --factory --port 8080 --reload
```

In another terminal:

```sh
cd frontend
npm ci
npm run dev
```

Open [localhost:5173](http://localhost:5173). Vite proxies `/api` to port 8080. API docs are at [localhost:8080/docs](http://localhost:8080/docs).

## Verify changes

```sh
python -m pytest --ignore=tests/integration -q
python -m evals.benchmark --output out/evaluation --release-gate
```

From `frontend/`, run `npm run typecheck`, `npm run build` and `npm run test:e2e`. Install the browser once with `npx playwright install chromium`. The browser harness starts its own fixture API and Vite server.

MongoDB integration tests require `docker compose up -d mongo` and `MONGODB_URI=mongodb://localhost:27017`. Then run `python -m pytest tests/integration -m integration`.

If Windows reports an npm file lock, stop the dev server before rerunning `npm ci`. Use `requirements-dev.txt` for tests; the runtime lock excludes test tools. Keep git updates, dependency installation and deployments as separate commands.

See [Contributing](../CONTRIBUTING.md) for checks and [Batch research tools](BATCH_PIPELINE.md) for generation jobs.
