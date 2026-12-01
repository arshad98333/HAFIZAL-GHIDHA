# Production hardening

## Scope and acceptance criteria

The release is decision support, with synthetic demonstrations clearly separated
from operational decisions. Food-law thresholds still require qualified approval;
software checks cannot certify those policies. Cloud deployment is a separate
release step after staging validation.

1. Sensitive reads and paid model calls require server-side authentication;
   pipeline administration requires a separate operator credential. Missing
   credentials disable protected features. Browser tokens stay in memory.
2. CORS uses configured origins, errors do not expose secrets, and requests have
   bounded input sizes. HTTP pipeline submission is disabled by default because
   the current executor is process-local; production batch work uses the CLI.
3. Raw scenario observations, not browser-supplied decisions, drive the rules.
   Citation identifier membership is never presented as factual verification.
4. Full-wave generation works with buffered allocations. Recovery checks retain
   decision-critical facts. Dataset splits and hashes identify actual content.
5. Quality gates fail on missing measurements, insufficient votes, poor absolute
   performance, and inadequate slice coverage. Job statuses reflect failure and
   cancellation; successful cleanup does not cancel a completed operation.
6. Training must never report success without producing a checkpoint. Unsupported
   training configurations fail explicitly. Offline validation is not training.
7. Regression tests reproduce the defects before fixes. All offline tests,
   lint, formatting, configured type checks, frontend build, and local API/UI
   checks pass. Cloud/GPU/legal checks not performed are recorded explicitly.

## Trust boundaries

Untrusted sources: browser requests, posted scenarios, generated model output,
export files, and model-judgment JSON. Protected assets: cloud spend, model/data
artifacts, shipment narratives, credentials, and audit integrity. Main abuse
cases: anonymous generation/training, fabricated browser decisions, model text
masquerading as verified law, resource exhaustion, and contaminated evaluation.

## Delivery slices

- API authentication, origin/input controls, and truthful capability boundaries.
- Job lifecycle and decision/citation integrity.
- Generation, quality metrics, holdout isolation, and provenance.
- Training contract, packaging, release checks, and operating documentation.

Changes build on the existing uncommitted deslop cleanup; the earlier review
describes baseline commit 62c772c and is retained as historical evidence.

## Implemented behavior

- Installed `agent-skills@agent-skills` version 0.6.18 from
  `addyosmani/agent-skills` using the requested Codex CLI marketplace workflow.
- Ask and LiveOps each make one model request instead of four and three.
  Ask is explicitly advisory. LiveOps recomputes the rule, disposition, and
  metrics from validated observations, and identifies their client provenance.
- Protected routes use separate access/operator bearer credentials with
  constant-time comparison. Explicit CORS origins, body size/deadline limits,
  per-process paid-request budgets, bounded model output/deadlines, and security
  headers apply. Credentials are held only in browser memory and never bundled.
- Citation results distinguish known identifiers from verified claims. Reports
  recompute identifier checks and state that their content was client supplied.
- Generation buffers extend every allocation dimension. Top-ups get new seeds;
  state IDs are deterministic; accepted artifacts retain their full text.
  Recovery requires the full temperature history and decision inputs, including
  sensor status, rather than accepting min/max summaries that change decisions.
- Embeddings are matched to their artifact bucket. Missing votes count against
  agreement, invalid judgments fail closed, failed inference lowers cell F1,
  and the first wave must meet the absolute 0.80 F1 floor. Under-sampled
  jurisdiction metrics are unmeasured. Repeated model agreement is no longer
  presented as human annotator kappa; Gate A requires that independent evidence.
- Training/evaluation share a SHA-256 holdout split. Rules provenance includes
  loaded guardrails, and dataset provenance hashes export bytes. The placeholder
  trainer exits unsuccessfully and cloud submission stays disabled.
- Inline and background development stages share a one-job admission guard.
  Job history is bounded, halted/cancelled statuses are truthful, and log sink
  cleanup removes its handler. HTTP execution remains disabled in production.
- API containers run without root. CI uses `npm ci`, TypeScript checking,
  production build, and an npm production-dependency audit.

## Run locally

Install `requirements-dev.txt` into the local virtual environment before running.
Start the API with `venv/Scripts/python.exe scripts/api_server.py --host 127.0.0.1
--port 8080`, and run `npm run dev -- --host 127.0.0.1` in `frontend`.
Simulation and random scenarios require no credentials. To use protected
features, inject distinct random `API_ACCESS_TOKEN` and `API_ADMIN_TOKEN`
secrets before starting the API. Each must have at least 32 characters; use
a secret manager for deployment. An administrator can generate a random token
with Python's `secrets.token_urlsafe(32)`. Paste the access token into the
browser's Access token field. Refreshing the tab clears it.

Use same-origin `/api` routing or list exact frontend origins as a JSON array
in `API_CORS_ORIGINS`. Do not expose Vite as the production web server. Serve
the built frontend behind HTTPS and configure ingress request/connection limits.
Budget limits are shared per API process, so scaling replicas requires an
ingress-wide quota and cost budget. Static role tokens are suitable only for
a restricted deployment; an enterprise rollout needs an identity gateway with
individual user identities, revocation, and audit attribution.

For development pipeline endpoints, set `ENVIRONMENT=development` and
`ENABLE_PIPELINE_API=true`, and supply the operator token. Do not enable this
mode in a deployed production environment. Jobs are not durable or coordinated
across workers. Use a supervised batch invocation for generation/evaluation;
there is no implemented GPU trainer to run.

## Remaining release gates

This is a hardened application for staging, not a certified production launch.
Before handling real shipments, the owner must complete:

1. Qualified food-safety/legal approval of thresholds and jurisdiction behavior;
   independent labeled evaluation and human agreement measurement.
2. A real GPU training implementation producing checkpoints, held-out evaluation,
   model registration/rollback, and a verified deployed inference endpoint.
3. Staging validation of Azure/Mongo credentials, access policies, backups and
   restores, monitoring/alerts, load behavior, and audit retention. Database
   clients still initialize per request, and operational reads can load whole
   waves; address pooling and database pagination before large-corpus traffic.
4. Enterprise identity and global quotas; durable orchestration if HTTP pipeline
   execution is required. Model/audit requests need deployment-specific retention
   and data handling approval. No authenticated IoT ingestion is implemented.
5. Regenerate/revalidate historical datasets: old truncated artifacts, old state
   IDs, and earlier gate scores do not acquire the new guarantees automatically.
   Judge-only reviews no longer satisfy the independent annotator-kappa gate.

No cloud deployment, paid inference, GPU training, or live database migration was
performed as part of this change. Docker/Mongo integration requires infrastructure
not available in this local session. A fresh Python 3.11.9 environment was
validated locally; CI still needs to exercise Linux and Python 3.12 before release.

## Dependency changes

The initial Python audit reported 92 advisories across 10 pinned packages. The
unused Azure ML SDK and its transitive stack were removed, reducing runtime pins
from 100 to 60. Targeted security updates cover aiohttp, multidict, PyJWT,
certifi, dnspython, PyMongo, urllib3, and Pillow. The refreshed runtime lockfile
reports no known vulnerabilities. Regenerate locks with a Python 3.11 target;
the development lock is constrained by the runtime lock.

Release notes were reviewed, including
[Pillow 13 removals and security fixes](https://pillow.readthedocs.io/en/stable/releasenotes/13.0.0.html),
[PyJWT](https://github.com/jpadilla/pyjwt/blob/master/CHANGELOG.rst),
[PyMongo](https://github.com/mongodb/mongo-python-driver/blob/master/doc/changelog.rst),
and [urllib3](https://github.com/urllib3/urllib3/blob/main/CHANGES.rst).
Pillow 13 requires Python 3.11+, consistent with this repository; no removed
Pillow APIs are used directly. Deployments using HTTPS proxies should verify
their proxy CA/client-certificate configuration after the urllib3 security fix.

## Validation evidence (2026-11-30)

| Check | Result |
|---|---|
| Fresh Python 3.11.9 environment, current dependency lock | 430 offline tests passed |
| Rules/guardrails coverage | 92% combined; rules 97%, guardrails 88% |
| Ruff lint and formatting | Passed |
| Repository-configured mypy scope | Passed (config, ports, fakes; not the whole backend) |
| TypeScript and Vite production build | Passed |
| Python runtime lock audit | No known vulnerabilities; 92 findings before remediation |
| npm production dependency audit | No known vulnerabilities |
| Live local HTTP smoke test | 120 product/fault/jurisdiction combinations passed through the UI proxy |
| Browser checks | Simulation, random LiveOps scenario, protected chat failure, English/Arabic controls |
| Mutation check | Inverting the F1 floor caused two regression failures; restored implementation passed |

The added regressions cover authentication/role separation, CORS and body limits,
stream deadlines and truncation, job cancellation/admission, inline responses,
forged LiveOps decisions, citation claims, allocation/seed errors, lossy recovery,
embedding buckets, missing/invalid votes, holdout exclusion, disabled training,
one-call advisory answers, and authenticated PDF generation.
