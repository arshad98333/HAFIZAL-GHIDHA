# Development guide

## Set up

Use Python 3.11 or 3.12 and Node.js 20. Run commands from the repository root unless stated otherwise.

```sh
python -m venv .venv
```

Activate with `source .venv/bin/activate` on Linux/macOS or `.\.venv\Scripts\Activate.ps1` in PowerShell. If Windows blocks activation, use `.\.venv\Scripts\python.exe` instead of `python`; no execution-policy change is needed.

```sh
python -m pip install -r requirements-dev.txt
```

Copy `.env.example` to `.env`. Simulation needs no database or model credentials. Advice needs MongoDB, a model provider and access credentials. Allow `http://localhost:5173` in `API_CORS_ORIGINS`. See [Auth0 setup](docs/AUTH0.md) for human and machine access.

## Run

```sh
python -m uvicorn cold_chain.api.app:create_app --factory --port 8080 --reload
```

In another terminal:

```sh
cd frontend
npm ci
npm run dev
```

Open [localhost:5173](http://localhost:5173). Vite proxies `/api` to port 8080; API documentation is at [localhost:8080/docs](http://localhost:8080/docs). Stop the dev server before reinstalling dependencies if Windows reports an npm file lock.

## Check changes

```sh
python -m ruff check cold_chain tests scripts evals
python -m ruff format --check cold_chain tests scripts evals
python -m mypy cold_chain/config.py cold_chain/ports.py cold_chain/adapters/fakes.py --ignore-missing-imports --follow-imports=skip
python -m pytest --ignore=tests/integration -q
python -m evals.benchmark --output out/evaluation --release-gate
```

For frontend changes, run these from `frontend/`:

```sh
npx playwright install chromium
npm run typecheck
npm run build
npm run test:e2e
```

The browser harness starts its own fixture API and Vite server. Set `EVAL_PYTHON` to the virtual environment's Python executable if needed. Never deploy the fixture server in `evals.server`.

For MongoDB integration tests, run `docker compose up -d mongo`, set `MONGODB_URI=mongodb://localhost:27017`, then run `python -m pytest tests/integration -m integration`. CI also checks dependencies, container builds and historical benchmark replay. See [evaluation scope](docs/EVALUATION.md).

## Submit a change

Keep `main` releasable. Use a short-lived branch such as `fix/citation-parser`, `feat/report-export` or `docs/local-setup`; automated changes use `codex/`. Open a focused PR, pass the required checks and squash merge. GitHub deletes merged branches.

Describe the problem, changed behavior and validation. Add regression tests for behavior changes. Preserve benchmark failures and unavailable providers. A missing result is not a pass.

Food-safety threshold changes need a primary source, jurisdiction, `RULES_VERSION` update and boundary tests. Qualified domain reviewers must approve thresholds before operational use.

## Keep the repository usable

Commit source, reference data, tests and reproducible evidence. Write local output to `out/`; keep credentials in ignored environment files or the deployment secret store. Update dependency locks with their `.in` inputs. Keep shared guidance in this guide, [operations](docs/operations.md) or [research](RESEARCH.md).

Report vulnerabilities through GitHub's private security advisory flow. Revoke exposed credentials at their issuer. Contributions use the [MIT license](LICENSE).
