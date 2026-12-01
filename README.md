# HAFIZAL-GHIDHA

Cold-chain decision support for Gulf food quality teams. Practise a shipment review, inspect the rule behind an assessment, and ask for advice in English or Arabic.

[Open the app](https://gidha.arshadify.online) · [How it works](https://gidha.arshadify.online/architecture) · [API reference](https://gcc-coldchain-api.grayfield-8c57c3df.uaenorth.azurecontainerapps.io/docs)

## Use it

1. **Simulate a shipment.** Choose a food, country and fault. Inspect the temperatures, missing evidence and rule-based assessment. No sign-in or model key needed.
2. **Ask for advice.** With authorised access, describe a concern and review the cited rules. Download a report for your quality team.
3. **Repeat a training case.** Keep the same settings and seed to reproduce a result.

Warehouse officers, transport supervisors, importers and training teams can use these flows. Python rules calculate practice outcomes; AI explains saved references. A qualified officer remains responsible for real shipment decisions.

This is a deployed portfolio application using synthetic shipments. Individual Auth0 sign-in and machine access are implemented but need tenant activation; the live app currently uses shared access tokens. Real sensor ingestion and model training are not implemented.

## Measured results

Azure baseline, **30 November 2026**. Small public-data samples; these scores do not establish food-safety accuracy.

| Check | Result | What it measures |
|---|---:|---|
| BFCL simple tool calls | 19 / 20 | Correct tool and arguments |
| BFCL irrelevant requests | 12 / 20 | Avoiding an unnecessary call |
| HotpotQA agent answers | 10 / 24 | Exact answer match |
| HotpotQA complete evidence | 3 / 24 | Correct answer with supporting facts |
| App advice citations | 25 / 36 | Only supplied reference identifiers; not claim accuracy |
| App advice response time | 4.73 seconds at the 95th percentile | 36 requests in this benchmark, not a production guarantee |

K2 was unavailable because its service address did not resolve. Its 148 scheduled cases remain in the report. Cost is unknown; the 36 app advice requests used 53,156 tokens. See [raw results and limitations](benchmarks/agentic/2026-11-30/FINDINGS.md) and the [reproduction protocol](docs/AGENTIC_EVALUATION.md).

The software release gate checks **91 policy examples, 5 artifact cases, 6 English/Arabic retrieval probes and 5,760 scenario combinations**. CI also tests access control, failures, reports and desktop/mobile journeys. [Evaluation scope](docs/EVALUATION.md) · [Current CI results](https://github.com/arshad98333/HAFIZAL-GHIDHA/actions)

## Run locally

Use Python 3.11 or 3.12 and Node.js 20. From a cloned checkout, create and activate a virtual environment, then copy `.env.example` to `.env`.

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

Open [localhost:5173](http://localhost:5173). Simulation uses the bundled rules. Advice also needs MongoDB, a model provider and access credentials. [Development guide](CONTRIBUTING.md) includes Windows setup, tests and contribution rules; [Auth0 setup](docs/AUTH0.md) covers people and automated assistants.

## Impact to measure

No customer time savings, waste reduction or ongoing availability measurements are available. A proposed pilot would compare at least 50 paired reviews against a **20% review-time reduction target**, with expert checks on decision quality. Proposed service targets are **99.5% monthly availability**, **95% of answers within 10 seconds** and **fewer than 1% failed answers**. These are targets, not achieved results.

Before a pilot: approve the rules with domain experts, improve evidence quality, make audit storage reliable and establish customer isolation. [Measures, ownership and operating limits](docs/operations.md#pilot-measures)

## Find your way

| Location | Purpose |
|---|---|
| `cold_chain/`, `frontend/` | API, shared rules, research CLI and web interface |
| `guardrails/`, `gcc_food_law_json/` | 85 reference rule entries and six country profiles |
| `tests/`, `evals/`, `benchmarks/` | Regression tests, evaluation harnesses and dated evidence |
| `scripts/`, `infra/`, `.github/` | Operator tools, infrastructure and checks |

[Engineering decisions](docs/architecture.md) · [Deploy and operate](docs/operations.md) · [Optional research pipeline](RESEARCH.md) · [MIT license](LICENSE)
