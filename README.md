# GCC Cold-Chain Advisory

English and Arabic decision-support software for Saudi Arabia, UAE, Qatar, Bahrain, Kuwait and Oman.

[Open the app](https://lively-river-053b63203.3.azurestaticapps.net) · [API documentation](https://gcc-coldchain-api.grayfield-8c57c3df.uaenorth.azurecontainerapps.io/docs)

## What works

- **Simulation:** deterministic temperature-log scenarios, configured disposition rules and evidence traces.
- **Ask:** advisory answers using the local reference packs, with retrieved rule IDs and PDF export.
- **LiveOps:** synthetic shipment scenarios with deterministic assessment and model narration.
- **Identity:** Auth0 human roles, separate machine credentials and server-enforced API permissions. See [setup and access matrix](docs/AUTH0.md).
- **Engineering portfolio:** a [separate case study](https://lively-river-053b63203.3.azurestaticapps.net/architecture) with architecture, request flows, tradeoffs and measured limitations.
- **Evaluation:** offline goldens, browser journeys, and public-data AI benchmarks with recorded failures and independent score replay.

Simulation is public. In Auth0 mode, people sign in through Universal Login and agents use client credentials; advisory, report and operational endpoints require specific scopes. Access tokens stay in memory. Explicit legacy mode retains separate reader/operator tokens for local fixtures and migration; Auth0 failures never fall back to it. The deployed advisory provider is configurable through `ADVISORY_PROVIDER=azure|k2`.

Answers do not authorize shipment release. Configured food-safety thresholds still require qualified review. Training compute and real IoT ingestion are not implemented, and HTTP pipeline execution is disabled in production.

## Development

Python 3.11 or 3.12 and Node.js 20 are supported.

```sh
python -m pip install -r requirements-dev.txt
python -m pytest --ignore=tests/integration -q
python -m uvicorn cold_chain.api.app:create_app --factory --port 8000
```

In another terminal:

```sh
cd frontend
npm ci
npm run dev
```

Use `.env.example` for configuration. Set distinct API credentials and explicit frontend origins before exposing protected features. See [the local runbook](docs/LOCAL_RUNBOOK.md).

## Evaluation evidence

| Evidence | Scope |
|---|---|
| [Software evaluation](docs/EVALUATION.md) | Rules, API behavior, browser journeys and bilingual retrieval |
| [AI methodology](docs/AGENTIC_EVALUATION.md) | Pinned HotpotQA/BFCL data, bounded tools, failure injection and scorer definitions |
| [Measured AI baseline](benchmarks/agentic/2026-11-30/FINDINGS.md) | Actual Azure results, including weak evidence grounding and unavailable K2 service |

The AI baseline describes its original source revision. CI checks out that revision to replay historical scores; current code is tested separately. Public dataset benchmarks are not official leaderboard submissions or safety certifications.

## Deployment

Use the manual **Deploy Web + API** GitHub Actions workflow on `main`. It runs tests and the retrieval release gate, builds an immutable ACR image, updates the existing API, verifies readiness, then publishes the UI. Azure authentication uses a scoped OIDC identity. Secrets remain in Azure Container Apps.

See [deployment setup and rollback](DEPLOYMENT-WEB.md). The separate batch-job workflow is manual and requires its own provisioned job; it is not the web deployment.

## Further reading

[Architecture](docs/architecture.md) · [Hardening](docs/PRODUCTION_HARDENING.md) · [Contribution guide](CONTRIBUTING.md) · [License](LICENSE)
