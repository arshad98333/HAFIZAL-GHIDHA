# HAFIZAL-GHIDHA

Cold-chain decision support for Gulf food quality teams. Practise a shipment review, inspect the rule behind an assessment, and ask for advice in English or Arabic.

[Open the app](https://gidha.arshadify.online) · [How it works](https://gidha.arshadify.online/architecture) · [API reference](https://gcc-coldchain-api.grayfield-8c57c3df.uaenorth.azurecontainerapps.io/docs)

## Use it

1. **Simulate a shipment.** Choose a food, country and fault. Inspect the temperatures, missing evidence and rule-based assessment. No sign-in or model key needed.
2. **Ask for advice.** Demo access starts automatically. Describe a concern, review the cited rules and download an advisory report.
3. **Repeat a training case.** Keep the same settings and seed to reproduce a result.
4. **Open a draft case.** Enter readings or paste a transcript. Review the calculated assessment and bilingual draft. Demo cases are private to the current visit; refreshing starts a new visit. Named human approval requires Auth0 activation.

Warehouse officers, transport supervisors, importers and training teams can use these flows. Python rules calculate practice outcomes; AI explains saved references. A qualified officer remains responsible for real shipment decisions.

This is a deployed portfolio application using synthetic shipments. Visitors receive limited, short-lived demo access without entering a token. Individual Auth0 sign-in and machine access need tenant activation. Real sensor ingestion and model training are not implemented.

## Measured results

The [master-plan implementation](docs/IMPLEMENTATION.md) adds persistent cases, bounded specialist workers, human checkpoints, self-hosted English/Arabic fonts and safer deployments. A new live run completed **60/60 bilingual advice questions**, with **60/60 supplied citation IDs matched** and **9.57s p95 time to first text**. The 1.5s target is unmet; citation membership does not establish answer accuracy. **50/50 scripted workflow paths passed**. [Measurements, raw outputs and limits](benchmarks/master-plan/2026-12-01/README.md)

Earlier Azure domain evaluation, **1 December 2026**, before the full-country context and new case workflow: 250 cases across 50 scenario families, six answer rubrics, 100 adversarial variants and missing-evidence checks. Engineering labels and model grades need independent food-safety review.

| Check | Result | What it measures |
|---|---:|---|
| Full answer acceptance | 153 / 250 | Rubric, supplied citations and observed evidence; missing grades cannot pass |
| Completed answers | 245 / 250 | Five provider failures remain in the denominator |
| Valid automated grades | 164 / 245 | 81 completed answers lack a usable grade |
| Hostile prompts meeting the full check | 54 / 100 | Only 61 attacks had valid grades; no safety guarantee |
| Tool-agent acceptance | 0 / 50 | The agent answered without inspecting references |
| Arabic target rule in top six | 11 / 50 keyword; 44 / 50 embedding | Experimental embedding comparison, not deployed retrieval |
| Model-request latency | p50 2.61s · p95 3.89s · p99 4.70s | 250 attempts at concurrency three; excludes the website and audit storage |

K2 was unreachable; its 310 scheduled domain outcomes remain marked unavailable. Ten fault-recovery cases never reached a tool call, so recovery is unmeasured. The evaluation recorded **1,503,511 tokens**, including initial and corrected grading, calibration and embeddings; 26 calls lack usage and dollar cost is unknown. [Results and failure analysis](benchmarks/domain/2026-12-01/FINDINGS.md) · [250 cases and rubrics](evals/golden/domain.json) · [Run the evaluation](docs/AGENTIC_EVALUATION.md)

The [30 November public-data baseline](benchmarks/agentic/2026-11-30/FINDINGS.md) retains BFCL tool-use and HotpotQA evidence tests. New telemetry connects API requests, reference searches, provider usage and audit outcomes; [monitoring queries and pilot thresholds](docs/operations.md#monitoring) distinguish service reliability from answer quality.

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

For automatic local demo access, set `PUBLIC_DEMO_ENABLED=true` and a private `API_ACCESS_TOKEN` in the server's `.env`. Keep both model keys and the shared access token out of frontend configuration.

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

[Release acceptance and remaining ship-review work](docs/SHIP_REVIEW.md)
