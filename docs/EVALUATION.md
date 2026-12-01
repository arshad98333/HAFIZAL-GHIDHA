# Evaluation scope

The release gate checks configured behavior, retrieval and failure handling. The separate public-data benchmark measures actual model responses. Neither establishes legal correctness or approval for real shipment decisions.

## Current software checks

| Boundary | Evidence |
|---|---|
| Observations → assessment | 91 policy goldens covering invalid/missing data, temperature and duration boundaries, expiry, sensor integrity and precedence |
| Simulation → response | 5,760 combinations: 4 foods × 5 faults × 6 countries × 4 formats × 3 seeds × 2 adversarial flags × 2 abstention flags |
| Record → training candidate | 5 artifact goldens plus extraction, leakage and pipeline-integrity regressions |
| Question → references | 3 English and 3 Arabic retrieval probes; all six pass after the bilingual retrieval repair |
| Domain question → answer | 250 custom cases, six rubric dimensions, 100 adversarial variants, missing-context checks and a separate 50-case tool-agent subset |
| Request → telemetry | Correlation, fragmented/interrupted streams, provider usage, audit failures and absence of sensitive text in telemetry |
| Provider → browser | Errors, truncated streams, empty responses, cancellation and unknown citations |
| Credentials → permissions | Reader/operator separation, Auth0 validation, endpoint scopes, quotas and disabled pipeline execution |
| Answer → report | PDF export with unspecified optional fields; client-content disclosure and identifier checks |
| Research → release | Missing measurements rejected, fixed holdout separation, dataset hashes and unsupported training rejection |

The finite simulation matrix is exhaustive only for those configured dimensions. Free text, arbitrary telemetry, concurrent failures and cloud behavior need further testing. Deterministic replay is not an independent legal oracle.

CI checks Python 3.11/3.12, MongoDB integration, desktop/mobile Chromium journeys, frontend types/build, dependency audits, container builds and historical score replay. [Current runs](https://github.com/arshad98333/HAFIZAL-GHIDHA/actions) contain the exact test counts and artifacts for each commit. Local Python 3.14 results do not replace the supported-version checks.

## Model evidence

The [1 December domain benchmark](../benchmarks/domain/2026-12-01/FINDINGS.md) adds 250 cases across 50 paired families, LLM rubric grades, red-team tests, tool recovery and a keyword/embedding comparison. Broader retrieval testing found the target rule in only 11/50 Arabic questions with the deployed retriever; passing six regression probes did not establish broad multilingual coverage. Model grades remain provisional and missing grades cannot pass.

The corrected [30 November public-data benchmark](../benchmarks/agentic/2026-11-30/FINDINGS.md) records public tool-use and question-answering results, 36 app advice samples and unavailable K2 cases. Both dated runs remain available. [Dataset versions, budgets, scoring and reproduction](AGENTIC_EVALUATION.md)

Keep the [original software report](../benchmarks/2026-11-30/REPORT.md) and diagnostic model run unchanged as historical evidence. Their source revisions, counts and failures describe those runs, including defects subsequently repaired. CI replays historical scores at their measured source revision and checks current application code separately.

## Golden set governance

`evals/golden/policy.json` pins configured rules independently of runtime `SPECS`. Do not generate expected outcomes from `label()` to make a failure pass. Preserve case IDs; add a regression for a discovered defect. Threshold changes need a source, policy-version update, boundary cases and qualified reviewer approval.

These public goldens are engineering references, not a sealed holdout or newly validated national law. The deterministic temperature rules are regional; country changes reference context. Keep training and independent evaluation data separate.

Before claiming operational accuracy, have two qualified reviewers score actual answers for unsafe release, source support and abstention, by country and language. Publish disagreements, failures and denominators. Fifty correlated scenario families cannot estimate rare safety failures. Scripted API/browser providers validate software behavior; the paid domain run measures actual model responses to hostile prompts.

## Reproduce

After [development setup](../CONTRIBUTING.md):

```sh
python -m pytest --ignore=tests/integration --cov=cold_chain --cov-branch --cov-report=json:out/evaluation/coverage.json --junitxml=out/evaluation/junit.xml -q
python -m evals.benchmark --output out/evaluation --release-gate
```

From `frontend/`, run `npm run typecheck`, `npm run build` and `npm run test:e2e`. Install Chromium once with `npx playwright install chromium`. `EVAL_PYTHON` selects the harness interpreter. The fixture API uses test-only credentials and an in-memory audit sink; never deploy `evals.server`.

The default benchmark mode fails engineering regressions; `--release-gate` also requires bilingual retrieval checks. Both preserve failed cases. CI uses the release gate without ignoring failures and retains downloadable artifacts for 30 days. Live paid model runs require the separate manual workflow.

Customer load, durable audit delivery, shared quotas, customer isolation, trusted sensor ingestion, business impact, Firefox/WebKit and expert approval remain outside the established evidence. [Operating limits and pilot measures](operations.md)
