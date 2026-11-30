# GCC Cold-Chain Compliance AI

**Live AI benchmarks:** [agent harness, public datasets and methodology](docs/AGENTIC_EVALUATION.md) · [HotpotQA, adapted BFCL and app-advisory results](benchmarks/agentic/2026-11-30/REPORT.md). Includes recorded API answers, tool trajectories, token usage and failure cases. These are capability measurements, not food-safety certification or official leaderboard submissions.

**Evaluation evidence:** [golden cases, test coverage and release findings](docs/EVALUATION.md) · [measured benchmark](benchmarks/2026-11-30/REPORT.md). The bilingual retrieval release gate currently fails; passing simulation regressions do not establish live model accuracy or legal approval.

[![License: MIT](https://img.shields.io/badge/license-MIT-3C3489)](LICENSE)
[![Python 3.11 | 3.12](https://img.shields.io/badge/python-3.11%20%7C%203.12-0C447C)](requirements.txt)
[![React UI](https://img.shields.io/badge/UI-React%20%2B%20Tailwind-0C447C)](frontend/)

Cold-chain decision-support software for **Saudi Arabia, UAE, Qatar, Bahrain, Kuwait, and Oman**. Synthetic artifacts receive deterministic labels from configured rules; food-safety thresholds still require qualified validation.

**Release status:** hardened for staging, not approved for real shipment decisions.
Ask and LiveOps provide advisory explanations; training is disabled because its
GPU loop is unimplemented. Protected API features require credentials. See
[production hardening, setup, and remaining release gates](docs/PRODUCTION_HARDENING.md)
and the [step-by-step engineering review](docs/PRODUCTION_ENGINEERING_REVIEW.md).

New to this repo? [**HOW_IT_WORKS.md**](HOW_IT_WORKS.md) explains what the app actually does, step by step, from a raw temperature reading to a trained model and from a browser click to an answer.

**Web dashboard:** bilingual English / Arabic · **API:** FastAPI · **Pipeline:** one command per goal

---

## Live deployment (Azure)

Production stack on Azure Container Apps (API) + Azure Static Web Apps (UI).
Deployed with `.\deploy.ps1` (pushes to GitHub, then rebuilds + redeploys
both). Last verified working end-to-end: 2026-09-03.

| Service | Base URL |
|---------|----------|
| **Web UI** | https://lively-river-053b63203.3.azurestaticapps.net · [alternate site](http://gidha.arshadify.online/) |
| **API** | https://gcc-coldchain-api.grayfield-8c57c3df.uaenorth.azurecontainerapps.io |
| **OpenAPI / Swagger** | https://gcc-coldchain-api.grayfield-8c57c3df.uaenorth.azurecontainerapps.io/docs |
| **ReDoc** | https://gcc-coldchain-api.grayfield-8c57c3df.uaenorth.azurecontainerapps.io/redoc |

### Live UI pages

| Page | URL |
|------|-----|
| Landing | https://lively-river-053b63203.3.azurestaticapps.net/ |
| Simulation | https://lively-river-053b63203.3.azurestaticapps.net/simulation |
| Dashboard | https://lively-river-053b63203.3.azurestaticapps.net/dashboard |
| Pipeline | https://lively-river-053b63203.3.azurestaticapps.net/pipeline |
| Setup guide | https://lively-river-053b63203.3.azurestaticapps.net/guide |
| Jobs | https://lively-river-053b63203.3.azurestaticapps.net/jobs |

The UI calls the API directly (CORS enabled). `VITE_API_BASE_URL` was set at deploy time to the API base URL above.

### Live API: meta & health

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | https://gcc-coldchain-api.grayfield-8c57c3df.uaenorth.azurecontainerapps.io/ | Service metadata |
| GET | https://gcc-coldchain-api.grayfield-8c57c3df.uaenorth.azurecontainerapps.io/health | Config liveness |
| GET | https://gcc-coldchain-api.grayfield-8c57c3df.uaenorth.azurecontainerapps.io/ready | MongoDB readiness |

### Live API: simulation

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | https://gcc-coldchain-api.grayfield-8c57c3df.uaenorth.azurecontainerapps.io/simulate | Deterministic demo: synthesize temps, rules-engine label, artifact preview (no LLM) |

```powershell
curl -X POST "https://gcc-coldchain-api.grayfield-8c57c3df.uaenorth.azurecontainerapps.io/simulate" `
  -H "Content-Type: application/json" `
  -d '{"product":"finfish_seafood","fault_mode":"door_open","jurisdiction":"AE","artifact_type":"logger_csv","seed":42}'
```

### Live API: waves (read)

Replace `{n}` with the wave number (for example, `1`).

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `.../waves/{n}/audit` | Wave summary (rows, kept, Gate A status) |
| GET | `.../waves/{n}/plan` | Read `plan.json` |
| GET | `.../waves/{n}/gate-a` | Read Gate A report |
| GET | `.../waves/{n}/gate-b` | Read Gate B report |
| GET | `.../waves/{n}/preflight` | Read preflight report |
| GET | `.../waves/{n}/decisions` | Decision log |
| GET | `.../waves/{n}/records` | Paginated generation log (`?limit=20&offset=0`) |
| GET | `.../waves/{n}/records/count` | Outcome counts |
| GET | `.../waves/{n}/kpi` | 12-KPI scorecard |

Example: https://gcc-coldchain-api.grayfield-8c57c3df.uaenorth.azurecontainerapps.io/waves/1/audit

### Live API: pipeline (write, background jobs)

POST returns `202 Accepted` with a `job_id`. Poll `/jobs/{id}` until `status` is `succeeded` or `failed`.

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `.../waves/{n}/plan` | Run wave planning |
| POST | `.../waves/{n}/generate` | Run corpus generation |
| POST | `.../waves/{n}/gate-a` | Run Gate A evaluation |
| POST | `.../waves/{n}/preflight` | Run preflight check |
| POST | `.../waves/{n}/train` | Run training submit |
| POST | `.../waves/{n}/gate-b` | Run Gate B evaluation |

Example: `POST https://gcc-coldchain-api.grayfield-8c57c3df.uaenorth.azurecontainerapps.io/waves/1/gate-a`

### Live API: jobs

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | https://gcc-coldchain-api.grayfield-8c57c3df.uaenorth.azurecontainerapps.io/jobs | List jobs (`?wave=1` optional) |
| GET | https://gcc-coldchain-api.grayfield-8c57c3df.uaenorth.azurecontainerapps.io/jobs/{id} | Job status and result |

### Live API: data

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | https://gcc-coldchain-api.grayfield-8c57c3df.uaenorth.azurecontainerapps.io/ledger | Training ledger |
| GET | https://gcc-coldchain-api.grayfield-8c57c3df.uaenorth.azurecontainerapps.io/coverage | Coverage matrix |

> **Note:** `...` = `https://gcc-coldchain-api.grayfield-8c57c3df.uaenorth.azurecontainerapps.io`  
> Jobs are in-memory on the API container; they reset when the app scales to zero or restarts.

---

## One command per goal

Windows and VS Code command files:

| Goal | Command |
|------|---------|
| **Run backend locally** | `.\run-backend.ps1` |
| **Run frontend locally** | `.\run-frontend.ps1` |
| **Push to GitHub + deploy to Azure** | `.\deploy.ps1` |

Each of these pulls the latest `main` first, so running them from VS Code
always brings the project up to date. Details and troubleshooting: see
[Run in VS Code, step by step](#run-in-vs-code-step-by-step) below and
[VSCODE-GUIDE.md](VSCODE-GUIDE.md).

**Other goals:**

| Goal | Windows (PowerShell) | Linux / macOS |
|------|----------------------|---------------|
| **Setup** (venv + deps) | `python -m venv venv; .\venv\Scripts\Activate.ps1; pip install -r requirements-dev.txt` | `make install` |
| **Re-score** existing data | `.\scripts\run.ps1` | `make run` |
| **Smoke test** (10 records) | `.\scripts\run.ps1 -Profile smoke` | `make run-smoke` |
| **Full wave** (~663 records) | `.\scripts\run.ps1 -Profile wave` | `make run-wave` |
| **Try simulation** | Open http://127.0.0.1:5173/simulation | same |
| **Pull latest main** (bootstrap) | `.\scripts\pull-main.ps1` | `git pull origin main` |
| **Update all** (git + deps + sync) | `.\scripts\update-all.ps1` | `make update-all` |
| **Update + deploy Azure** | `.\scripts\update-all.ps1 -Deploy` | `make update-all DEPLOY=1` |
| **Sync to `-main` folder** | `.\scripts\watch-sync-desktop.ps1` | `./scripts/sync-desktop-folder.ps1` |
| **Health check** | `python -m cold_chain.runner health` | `make health` |

Open **http://127.0.0.1:5173** (UI) · **http://127.0.0.1:8080/docs** (API)

---

## Run in VS Code, step by step

1. `File > Open Folder...` and open the repo folder (for example,
   `C:\Users\HI\Desktop\HAFIZAL-GHIDHA-main`).
2. Make sure `.env` exists in the repo root with real values for
   `MONGODB_URI`, `K2_API_KEY`, `K2_BASE_URL`, etc. (copy `.env.example` if
   you don't have one).
3. Open a terminal (`` Ctrl+` ``), split it into two (click the `+`), and run
   one command in each:

   Terminal 1: backend
   ```powershell
   .\run-backend.ps1
   ```
   Pulls latest `main`, installs Python deps, starts the API with reload on
   `http://127.0.0.1:8080`.

   Terminal 2: frontend
   ```powershell
   .\run-frontend.ps1
   ```
   Pulls latest `main`, runs `npm install`, starts Vite on
   `http://127.0.0.1:5173`.
4. Open **http://127.0.0.1:5173** in a browser. The dashboard connects to the
   local backend automatically.
5. When you're ready to publish a change, open a third terminal and run:
   ```powershell
   .\deploy.ps1
   ```
   This commits and pushes to GitHub (`main`), then rebuilds and redeploys
   both the API (Azure Container Apps) and UI (Azure Static Web Apps). See
   [Live deployment](#live-deployment-azure) for the resulting URLs.

Useful flags: `-NoPull` (skip the git pull), `-NoInstall` (skip
pip/npm install), `-Port <n>` on the run scripts; `-SkipGitHub` /
`-SkipAzure` / `-SkipApiImage` on `deploy.ps1`. Full guide with
troubleshooting: [VSCODE-GUIDE.md](VSCODE-GUIDE.md).

---

## First-time setup (one block)

```powershell
# Windows
git clone https://github.com/arshad98333/HAFIZAL-GHIDHA.git
cd HAFIZAL-GHIDHA
git checkout main
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
copy .env.example .env   # fill MONGODB_URI, AZURE_OPENAI_ENDPOINT, etc.
az login
.\scripts\run.ps1 -Profile smoke
```

```bash
# Linux / macOS
git clone https://github.com/arshad98333/HAFIZAL-GHIDHA.git && cd HAFIZAL-GHIDHA
make install
cp .env.example .env
az login
make run-smoke
```

---

## Web UI + API (local)

Terminal 1: API
```powershell
.\run-backend.ps1                  # Windows / VS Code (recommended -- see below)
.\scripts\api_server.ps1          # Windows, older script
make api                            # Linux/macOS
```

Terminal 2: React dashboard
```powershell
.\run-frontend.ps1                 # Windows / VS Code (recommended -- see below)
.\scripts\ui.ps1                    # Windows, older script
make ui                             # Linux/macOS
```

The UI proxies `/api` → `http://127.0.0.1:8080`. Configure via `frontend/.env`:

```
VITE_API_BASE_URL=/api
VITE_API_PROXY_TARGET=http://127.0.0.1:8080
```

### UI pages

| Page | URL | Purpose |
|------|-----|---------|
| Landing | `/` | GSO business value, SEO |
| **Simulation** | `/simulation` | Interactive demo: inputs → temps → rules engine |
| **Ask** | `/ask` | Advisory answers using the loaded rules and one model call; requires `API_ACCESS_TOKEN` and `K2_API_KEY` |
| Dashboard | `/dashboard` | Wave audit, Gate A, health |
| Pipeline | `/pipeline` | Trigger plan / generate / gate-a |
| Guide | `/guide` | Copy-paste single commands |
| Jobs | `/jobs` | Background job status |

Toggle **EN / عربي** in the header (RTL layout for Arabic).

---

## API endpoints (local)

For local development, base URL is **http://127.0.0.1:8080**. See [Live deployment](#live-deployment-azure) for production URLs.

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | Service metadata |
| GET | `/health` | Config liveness |
| GET | `/ready` | MongoDB ping |
| POST | `/simulate` | Deterministic demo (no Mongo/LLM) |
| GET | `/waves/{n}/audit` | Wave summary |
| GET | `/waves/{n}/plan` | Read plan |
| GET | `/waves/{n}/gate-a` | Read Gate A report |
| GET | `/waves/{n}/gate-b` | Read Gate B report |
| GET | `/waves/{n}/preflight` | Read preflight |
| GET | `/waves/{n}/decisions` | Decision log |
| GET | `/waves/{n}/records` | Paginated records |
| GET | `/waves/{n}/records/count` | Outcome counts |
| GET | `/waves/{n}/kpi` | 12 KPI scorecard |
| POST | `/waves/{n}/plan` | Run plan (background job) |
| POST | `/waves/{n}/generate` | Run generate |
| POST | `/waves/{n}/gate-a` | Run Gate A |
| POST | `/waves/{n}/preflight` | Run preflight |
| POST | `/waves/{n}/train` | Run train |
| POST | `/waves/{n}/gate-b` | Run Gate B |
| GET | `/jobs` | List jobs |
| GET | `/jobs/{id}` | Job status |
| GET | `/ledger` | Training ledger |
| GET | `/coverage` | Coverage matrix |
| POST | `/compliance/ask` | Streams one advisory K2 response using `guardrails/` and `gcc_food_law_json/`. Requires an access token; returns 503 if the feature is unconfigured. |

Full OpenAPI: **http://127.0.0.1:8080/docs**

---

## Compliance Q&A chat (K2-Think-v2)

The `/ask` page streams one advisory answer using K2-Think-v2 and the loaded
rules. The API attempts to record the exchange in MongoDB's `qa_log` collection.
Citation checks match identifiers; they don't verify the answer's claims.
Use the Access token field before asking a question.

Set these optional values in `.env`. Without them, the chat endpoint returns 503:

```
K2_API_KEY=your-key
K2_BASE_URL=https://api.k2think.ai/v1
K2_MODEL=MBZUAI-IFM/K2-Think-v2
K2_MAX_CONCURRENCY=4
```

This is unrelated to the training pipeline's Azure OpenAI render/screen/judge
path. See `TESTING_REPORT_azure_review_migration.md` for why K2 was removed
from *that* path previously. **Before relying on this in production**,
confirm the deployed API container (Azure Container Apps) actually has
network access to `api.k2think.ai`; a blocked connection stopped the earlier integration.

---

## Deploy to Azure

| Component | Azure service | Image / artifact |
|-----------|---------------|------------------|
| **API** | Container Apps (HTTP, scale-to-zero) | `Dockerfile.api` |
| **UI** | Static Web Apps | `frontend/dist` |
| **Pipeline batch** | Container Apps Job | `Dockerfile` |

Run after `az login` on Windows. This command also pushes to GitHub:

```powershell
.\deploy.ps1
```

Azure only (no GitHub push): `.\deploy.ps1 -SkipGitHub`, or call the
underlying script directly:

```powershell
.\scripts\deploy-azure-web.ps1
```

The script builds the API image in Azure Container Registry without local Docker or GitHub CLI.

**GitHub Actions:** `.github/workflows/deploy-web.yml` (manual dispatch, check **provision** on first run).

See [DEPLOYMENT-WEB.md](DEPLOYMENT-WEB.md) for details. Batch pipeline: [DEPLOYMENT.md](DEPLOYMENT.md).

---

## Troubleshooting

| Issue | Fix |
|-------|-----|
| `uvicorn` not found on Windows | `.\run-backend.ps1` (uses its own venv) |
| Gate A fails on rescore | Reset MongoDB: `python scripts/reset_pipeline_state.py --yes --wave 1` then `.\scripts\run.ps1 -Profile wave` |
| PowerShell parse error | `git pull origin main` (ASCII-only `.ps1` scripts) |
| UI cannot reach API | Start API first; check `frontend/.env` proxy target |
| `update-all.ps1` not found | Repo is behind GitHub `main`. Run `.\scripts\sync-desktop-folder.ps1` (fetches latest), then `.\scripts\update-all.ps1`. Or: `git pull origin main` / `.\scripts\pull-main.ps1` |
| `git push` says "no upstream branch" | Fixed as of `.\deploy.ps1` -- it always passes `-u/--set-upstream`. If you hit it outside `deploy.ps1`: `git push -u origin main` once. |
| PowerShell throws `NativeCommandError`/`NativeCommandExitException` on a git call | Fixed in `run-backend.ps1` / `run-frontend.ps1` / `deploy.ps1` -- every git call now runs through an `Invoke-Git` helper that isolates `$ErrorActionPreference` per call instead of relying on `$PSNativeCommandUseErrorActionPreference` alone. `git pull origin main` to pick up the fix if you're on an older copy. |
| "HTTP 500" (blank, no message) on the deployed `/ask` page | Was two Azure deploy gaps: `K2_API_KEY`/`K2_BASE_URL` were never wired into the Container App, and `minReplicas: 0` caused cold-start 500s. Both fixed in `infra/web-stack.json` / `scripts/deploy-azure-web.ps1` -- redeploy with `.\deploy.ps1`. |

---

## Architecture

```
React UI (Static Web App)  →  FastAPI (Container Apps HTTP)
                                    ↓
                              cold_chain.runner stages
                                    ↓
                              MongoDB Atlas logbook
```

Executive summary: [`One_Engine_Six_Jurisdictions.pdf`](One_Engine_Six_Jurisdictions.pdf)

License: MIT
