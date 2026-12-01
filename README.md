# HAFIZAL-GHIDHA

Cold-chain decision support for food quality teams in the Gulf. Explore shipment scenarios, inspect the rules behind an assessment, and ask for an advisory explanation in English or Arabic.

[Try the app](https://gidha.arshadify.online) · [Engineering case study](https://gidha.arshadify.online/architecture) · [API reference](https://gcc-coldchain-api.grayfield-8c57c3df.uaenorth.azurecontainerapps.io/docs)

## Capabilities

| For | Use |
|---|---|
| Warehouse QA officers | Assess excursions, partial thawing, missing readings and expiry |
| Transport supervisors | Practise hold and escalation decisions with synthetic shipments |
| Importers, distributors and retailers | Consult loaded reference rules and export advisory reports |
| Training teams | Repeat scenarios and compare the resulting rule traces |

Python rules determine scenario outcomes. The configured Azure or K2 model explains retrieved rules; a qualified officer remains responsible for real shipment decisions. This is a portfolio application with synthetic data. Sensor ingestion and model training remain outside the implemented scope.

## Run locally

Use Python 3.11 or 3.12 and Node.js 20. Create a virtual environment, then:

```sh
python -m pip install -r requirements-dev.txt
python -m uvicorn cold_chain.api.app:create_app --factory --port 8080
```

In a second terminal:

```sh
cd frontend
npm ci
npm run dev
```

Start with [the local runbook](docs/LOCAL_RUNBOOK.md) for environment settings and Windows commands. Simulation needs no model credentials. Auth0 supports human roles and machine clients; tenant activation requires the [Auth0 setup](docs/AUTH0.md). The current deployment uses the legacy token mode until that setup is complete.

## Engineering evidence

- [Architecture and tradeoffs](docs/architecture.md): shared Python rules, bounded AI access, deployment and trust boundaries.
- [Software evaluation](docs/EVALUATION.md): policy goldens, browser journeys and failure cases.
- [Public-data AI benchmarks](benchmarks/agentic/2026-11-30/FINDINGS.md): Azure results, scoring limits and unavailable K2 cases. [Reproduce the measurements](docs/AGENTIC_EVALUATION.md).

Historical benchmark records identify their source revision and dataset checksums. CI replays those scores against the measured revision and tests current code separately.

## Maintain and release

Use short-lived branches and merge through a green pull request to `main`. The manual **Deploy Web + API** workflow builds a commit-tagged image, checks API readiness and publishes the frontend.

[Contributing](CONTRIBUTING.md) · [Deployment and rollback](DEPLOYMENT-WEB.md) · [Operations](docs/operations.md) · [Batch research tools](docs/BATCH_PIPELINE.md) · [MIT license](LICENSE)
