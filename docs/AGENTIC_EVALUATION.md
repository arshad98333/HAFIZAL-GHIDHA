# Agentic AI evaluation

This harness measures actual configured AI services using public data. It is separate from [the software regression benchmark](EVALUATION.md). The production app currently has advisory model calls and deterministic rules; the bounded tool agent added here is an evaluation environment, not a deployed feature.

## Tracks and independent oracles

| Track | Input and environment | Scoring |
|---|---|---|
| HotpotQA direct | Question and all ten distractor documents; one completion | Official-formula answer EM/F1, supporting-sentence EM/F1, joint EM/F1 |
| HotpotQA agent | Question and document titles; read-only `search` and `read`; up to eight model turns | Same metrics plus evidence-observed and exact grounded success |
| HotpotQA agent fault | Same questions; first tool request returns a retryable failure | Same metrics; paired comparison to the normal agent and recorded recovery |
| Adapted BFCL simple Python | Public function definitions and questions | One exact function call, arguments checked against allowed reference values |
| Adapted BFCL irrelevance | Public questions with unsuitable or insufficient tools | Empty call array; any tool call is a failure |
| App advisory | Actual retrieval and `build_step_messages`, 12 English/Arabic challenges, three repeats | Citation identifier membership only; qualified safety/entailment review pending |
| Embedding retrieval | Same Hotpot questions; cosine ranking of ten local documents | Gold supporting-document recall@2/@5, complete support@2, reciprocal rank |

Hotpot **grounded success** requires answer EM, supporting-fact EM, and every cited sentence actually observed. A plausible answer from model memory cannot pass without retrieved evidence. Search returns titles only; read returns numbered sentences. Tool execution never has access to answers or gold supporting facts. The model sees no benchmark labels. Tools cannot access the network, filesystem, shell, or another case's corpus.

BFCL scoring accepts the source's explicitly enumerated alternatives and omission of optional parameters represented by `""`. Unknown arguments, incorrect names, extra calls and boolean/number coercion fail. Lists preserve order and strings require exact equality. The official BFCL AST checker has additional normalization and language-specific logic; these adapted scores are not leaderboard comparable. Model-generated code is never executed.

## Dataset and sampling protocol

`evals/agentic/datasets.lock.json` pins upstream repository revisions, download URLs, byte lengths and SHA-256 hashes. Downloads are verified before use, including existing caches. The default sample takes the lowest SHA-256 values of `hafizal-public-v1:<case_id>`: 24 HotpotQA validation/distractor rows and 20 rows from each BFCL category. Selection depends only on IDs, not answers or outcomes. The same selected IDs are used for both language models and all Hotpot modes. The Hotpot sample contains 20 bridge and 4 comparison questions; results include type slices.

The public validation/development data is not a sealed holdout and may have appeared in model pretraining. Do not use these numbers to claim generalization, clinical/legal competence, or state-of-the-art ranking. After prompt tuning, use a new preregistered held-out sample and retain previous results. `data/golden/` remains untouched; these public datasets are not that sealed training gate.

Dataset and derivative-artifact licenses and attribution are in [NOTICE](../evals/agentic/NOTICE.md).

## Model coverage and transport

- **gpt-5.4-mini**: configured Azure Responses API. The benchmark uses the resource API key, a 2,048 output-token cap and temperature zero. The app's pipeline client uses managed identity; this benchmark does not exercise that authentication path.
- **MBZUAI-IFM/K2-Think-v2**: configured K2 Chat Completions API. The benchmark requests non-streaming JSON with the same cap and temperature. This measures capability, not the app's SSE transport. The configured hostname failed DNS resolution during the measured run; blocked rows retain the full intended test inventory.
- **text-embedding-3-large**: configured Azure embeddings API, batches of up to 32 inputs. This is a capability baseline; Ask currently uses keyword retrieval, not these embeddings.
- **Qwen/Qwen2.5-0.5B-Instruct**: configured training base, with no student inference endpoint or inference key. No student-model quality result is claimed. The training GPU loop is unimplemented.

The provider adapter selects the final-answer message from Azure Responses rather than concatenating commentary and final messages. Hidden reasoning content is not requested or recorded. Token usage includes provider-reported reasoning-token counts where supplied, but no reasoning text. Model aliases and actual response model identifiers are saved; an immutable weight/version identifier is not exposed by the service.

## Harness controls

- At most eight turns per agent case, two attempts per model call, 90 seconds per HTTP attempt, 600 seconds per case and three concurrent cases by default. Permanent HTTP errors are not retried. Embedding requests are single-attempt and stop on the first failed batch.
- Strict JSON parsing rejects duplicate keys, non-finite numbers, multiple objects and markdown fences. Invalid outputs earn zero task credit; no answer repair or successful-only reruns.
- Each case is appended to `cases.jsonl` immediately. Resuming requires an identical fingerprint of source hashes, dataset revisions, selected IDs, model endpoints and run configuration. Existing completed, failed and blocked rows are not silently retried; use a new run directory for a new attempt.
- Preflight-blocked models are unavailable, not zero-quality models. For attempted tracks, provider errors, invalid output and budget exhaustion remain in score denominators. Raw final answers, tool actions, observations, retries, latency and usage remain auditable.
- Reports use nearest-rank p95 and Wilson 95% intervals for binary rates. Repeated advisory prompts are correlated; their intervals are descriptive. Means are per case, not token-weighted. Report paired normal/fault results rather than comparing independently selected samples.
- Cost is `null` because account-specific pricing has not been verified. Token usage and missing-usage counts are reported. Timeouts may leave a billed in-flight request whose usage is unavailable. Preflight and embedding usage are separate from per-track totals; diagnostic-run usage is retained separately.

## Reproduce

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements-dev.txt -r evals/agentic/requirements.txt
.\venv\Scripts\python.exe -m evals.agentic.datasets
.\venv\Scripts\python.exe -m pytest tests/test_agentic_benchmarks.py -q
.\venv\Scripts\python.exe -m evals.agentic.run --output benchmarks/agentic/my-run
.\venv\Scripts\python.exe -m evals.agentic.embeddings --output benchmarks/agentic/my-run/embeddings.json
.\venv\Scripts\python.exe scripts/verify_agentic_artifacts.py benchmarks/agentic/my-run
```

Use `python` on Linux. Existing `.env` variables or process environment provide credentials; keys are never included in artifacts. Run directories are append-only; select a new directory to rerun. `--hotpot`, `--bfcl`, `--seed` and `--concurrency` control scale, and are fingerprinted. The default language-model schedule is 148 cases per provider, bounded above by 484 logical calls per provider plus preflight, with at most two HTTP attempts per call. A full maximum-length run may be materially more expensive than this baseline.

CI runs deterministic harness tests without credentials. A separate **manual** workflow performs paid live runs with repository secrets and uploads results even on failure. There is no automatic paid evaluation on pull requests and no deployment.

## Publication and release interpretation

The [measured baseline](../benchmarks/agentic/2026-11-30/REPORT.md) is accompanied by its manifest, raw case trajectories, aggregate JSON, embeddings and verification evidence. The first run is retained in `2026-11-30-diagnostic`; its generative quality scores are invalidated by a confirmed response-message concatenation bug. The corrected run is a full rerun with a new fingerprint. No low-scoring cases were selectively removed.

These results expose capability and harness weaknesses. They do not grant a release pass: app-specific domain goldens still require two independent qualified reviewers, citation entailment is not automatically checked, K2 availability is unresolved, and multilingual retrieval needs broader validation beyond the six passing English/Arabic regression probes. Averages cannot override a confirmed unsafe shipment-release answer.
