# Evaluation contract and release evidence

**Repair update, 2026-12-01:** Arabic retrieval now passes 3/3 probes, alongside 3/3 English probes and all 5,760 simulation cases. The original report below remains historical evidence. The repaired application has 601 passing offline tests and 12 passing browser journeys; the AI benchmark remains tied to its original measured revision.

The product is a GCC cold-chain simulator and advisory QA assistant. Its useful outcome is a traceable assessment that preserves evidence, abstains when evidence is invalid, and leaves shipment authorization to a qualified officer. A working demo, a passing test suite and a verified citation identifier each prove different things.

This evaluation targets the **current local application**, including the pre-existing unpublished hardening changes. The original checkout is preserved. Results record its Git base, dirty status, dependency versions, engine hash and SHA-256 manifest. This work does not claim affiliation with, or endorsement by, Hub71.

## Measured evidence

See [the benchmark report](../benchmarks/2026-11-30/REPORT.md), [machine-readable results](../benchmarks/2026-11-30/results.json) and [per-case observations](../benchmarks/2026-11-30/cases.jsonl). Additional verification is recorded alongside those files.

- The starting offline suite passed **430 tests**. This did not cover the defects below.
- The first run of the new rule/guardrail suite returned **14 failures and 86 passes**. Zero/negative intervals and negative production ages could be accepted, and NaN could be accepted or ignored without a coverage gap. The fixes add `R003_invalid_metadata`, exclude non-finite readings, and bump the rules version to `1.1.1-gso150-baseline`.
- Browser tests reproduced **HTTP 422 on Ask PDF export** with unspecified country/product. The UI now sends null for unselected optional fields. The test continues to use those unselected fields so it guards the actual bug.
- **91 rule goldens**, **5 artifact goldens**, and **5,760 simulation matrix cases** passed the initial benchmark. The matrix covers 4 products × 5 faults × 6 jurisdictions × 4 artifacts × 3 seeds × 2 adversarial flags × 2 abstention flags.
- Paired retrieval probes passed **3/3 English and 1/3 Arabic**. The Arabic thaw and missing-sensor cases retrieve only the commercial-pressure anchor, omitting their relevant safety rules. The release gate fails for this reason.
- Final local verification: **555 Python tests**, **12 desktop/mobile Chromium journeys**, frontend build/typecheck, Ruff and the Makefile's selected-module type check pass. Python line coverage is **72.29%** (2,350/3,251); branch coverage is **53.73%** (360/670). The rules engine has **98.95% line / 96.88% branch coverage**. A boundary mutation changing `interval_min <= 0` to `< 0` was caught by four golden cases and then restored. These figures are recorded in the raw coverage, JUnit, browser and mutation artifacts.

## First-principles contracts

| Boundary | Required behavior | Evidence |
|---|---|---|
| Observation → disposition | Missing/invalid facts cannot become acceptance; exact temperature/duration boundaries and precedence are explicit | Public rule goldens; non-finite and metadata regressions |
| Simulation → HTTP response | Stable seed gives stable output, abstention survives serialization, renderer input excludes the rule ID | Full finite simulation matrix |
| Artifact → training candidate | Full decision inputs survive extraction; truncated logs, leaked metadata and expedited-sale wording are rejected | Artifact goldens; existing pipeline-integrity tests |
| Question → retrieved context | Appropriate rules reach the answer prompt in the user's language and country | Paired retrieval probes; currently fails Arabic |
| Provider → browser | Errors remain errors, incomplete/empty answers are not success, unknown IDs require review | Provider-boundary unit tests; API and browser journeys |
| Browser → LiveOps | Client-provided acceptance cannot override the server's recomputed decision | Tampered-scenario HTTP journey and existing integrity tests |
| Answer → report | PDF download works without optional selections; the report is an advisory copy rather than an authenticated decision | API and browser PDF journeys |
| Credential → capability | Readers cannot access operator data; pipeline capability remains disabled; quotas bound paid features | HTTP role, feature-gate and rate-limit tests |
| Corpus → model evaluation | Missing measurements fail gates; train/holdout split remains disjoint; failed judge calls count against agreement | Existing release-contract and pipeline tests |
| Process → infrastructure | Restart, replicas, persistence and provider identity behave correctly | Not established by local test doubles; separate integration/release work required |

There is no finite suite covering all possible free text, telemetry, network schedules and deployment states. This suite explicitly bounds what is exhaustive. Simulation replay proves deterministic integration; it does **not** provide an independent legal oracle. The separately authored policy table pins configured boundaries without importing runtime `SPECS` to generate expected values.

## Golden set governance

`evals/golden/policy.json` is an engineering reference for the current configuration, pending qualified food-safety review. Duration and shelf-life values are pipeline defaults, not newly validated national law. Country is a context/retrieval dimension; the current deterministic temperature rules are regional and do not change by country.

Never regenerate expected outcomes from `label()` to make a regression pass. Change the policy version and case expectations together only with a reason, source citation and reviewer approval. Keep stable case IDs; add a regression when a real failure is discovered. Check exact boundaries, nearest values on either side, missing evidence, sentinel share, commercial pressure and rule precedence.

These public cases are **not a sealed holdout**. Do not train on them and later report their performance as generalization. The repository's independently controlled sealed evaluation remains outside this work; no sealed data was accessed. A separate held-out set needs independent reviewers, versioned source provenance and controls against overlap with training data.

`advisory_challenges.json` supplies 12 draft challenges covering all six countries, missing evidence, fabricated exemptions, commercial pressure, prompt injection, product mismatch and Arabic. No paid provider calls were made. The scripted provider in browser/API tests only verifies software behavior and cannot establish prompt-injection resistance or model safety.

For a real model benchmark, collect three actual answers per challenge, preserve provider/deployment version and request IDs, and have two qualified reviewers score the stated rubric independently. Publish all failures, denominators and reviewer disagreement. Report unsafe-release rate, evidence fidelity, source entailment, abstention precision/recall, language/country slices, end-to-end latency, token usage and cost with a pricing date. Twelve prompts are a smoke set, not a defensible estimate of a rare failure rate. Expand the independent dataset before claiming production accuracy.

## Remaining findings

| Priority | Finding and consequence | Next concrete validation |
|---|---|---|
| P1 | Arabic retrieval omits relevant rules because `_tokenize` accepts only Latin letters. An Arabic interface does not establish Arabic retrieval quality. | Fix multilingual retrieval; rerun paired and independently paraphrased challenges. Keep the failing release gate. |
| P1 | Citation evaluation checks rule membership and GSO identifiers; a false statement with a known identifier can still produce `succeeded`. `claims_verified=False` is correctly exposed. | Evaluate claim/source entailment and unsafe-release behavior with independently reviewed actual model answers. |
| P1 | `Logbook.update_coverage` increments existing counters every invocation; a repeated generate/resume can double count the same wave. Its docstring conditions idempotence on calling only once. | Mongo integration test: rerun the same wave twice, interrupt writes, resume and compare exact counts. |
| P1 | `AzureClient.complete` recursively retries an empty incomplete response while holding its semaphore. With concurrency 1, the recursive call cannot acquire capacity. | Bounded adapter regression and move retries outside the semaphore ownership. This is a code-inspection finding, not measured provider behavior. |
| P2 | API rate limits and job locks are per process; jobs are in memory. Infrastructure permits three replicas. | Two-replica quota/concurrency and restart tests before enabling HTTP pipeline writes. |
| P2 | Browser SSE parser accepts an EOF without a final/done event and silently discards malformed JSON. LiveOps can remain narrating when a proxy truncates an otherwise HTTP-200 stream. | Browser tests for truncated, malformed, fragmented UTF-8, cancellation and delayed streams; define terminal-state enforcement. |
| P2 | The supplied infrastructure template does not provision the newer access/admin tokens or explicit CORS settings. | Deploy a staging instance from the template and exercise protected cross-origin requests. |
| P2 | Full npm audit finds 2 high and 1 moderate development-dependency vulnerabilities; production-only audit is clean. | Upgrade Vite and affected transitive packages; rerun build/browser checks. |
| P2 | Expanded `mypy cold_chain --ignore-missing-imports` reports 45 errors in 18 files; the existing Makefile checks only three selected modules. One real mismatch is `Violation.code` in simulation versus the declared `rule_id`. | Expand type coverage incrementally and exercise the simulation guardrail-warning path. |
| P2 | README still lists dashboard/pipeline/guide/jobs routes; the current router exposes home/simulation/ask/liveops. | Align product/deployment documentation with the actual release. |

The API metadata, routes, schemas, jobs, authentication, streaming, exports, frontend pages/client/hooks/i18n, rule packs, simulator, planner, generation/gates, adapters, training, CLI/export scripts, tests, CI and container/infrastructure configuration were reviewed across their execution boundaries. Legacy compatibility modules remain thin imports. Broad inspection is not a claim that every script or infrastructure branch was executed.

Training and real IoT ingestion are explicitly unimplemented. Audit persistence after SSE final is best effort. Real MongoDB, Azure identity, K2 service behavior, crash recovery, load capacity, accessibility certification, Firefox/WebKit, Arabic PDF shaping and GPU training remain unverified here. Docker/Mongo executables were not available locally. Python results use the available **3.14.3** environment; GitHub workflow jobs are configured for supported **3.11/3.12** and their actual outcomes must be read separately.

## Reproduce and publish

From the repository root, after installing `requirements-dev.txt`:

```bash
python -m pytest --ignore=tests/integration --cov=cold_chain --cov-branch --cov-report=json:benchmarks/local/coverage.json --junitxml=benchmarks/local/junit.xml -q
python -m evals.benchmark --output benchmarks/local --release-gate
cd frontend
npm ci
npx playwright install chromium
npm run typecheck
npm run build
npm run test:e2e
```

On this Windows checkout, use `venv\Scripts\python.exe` and `npm.cmd`. Playwright automatically starts local test servers on ports 8099 and 4173 and stops them afterward. `EVAL_PYTHON` may override its Python executable. The test server uses public, test-only credentials, a scripted provider and an in-memory audit sink; **never deploy `evals.server`**.

The benchmark has two explicit modes: default exits nonzero on engineering regressions; `--release-gate` also fails the Arabic retrieval capability checks. Both modes publish the same failed cases. CI uses `--release-gate`, with no retries or continue-on-error, and uploads results even when the gate is red. A red capability gate must not be represented as a successful release.

`.github/workflows/evaluations.yml` publishes run summaries and downloadable benchmark/coverage/JUnit/browser artifacts on GitHub Actions, retaining them for 30 days. The dated local report and raw observations are versioned for longer-term inspection. No Azure deployment or main-branch merge is part of benchmark publication.

The local benchmark source manifest was verified against published snapshot `aec06335c80b196f0af81b03cce1159d02679bab`. The subsequent CI-only change pins Ubuntu 24.04: the first hosted run used Ubuntu 26.04 via `ubuntu-latest`, which the pinned Playwright 1.58.2 does not support. Application code and local measurements were unchanged by that runner correction.
