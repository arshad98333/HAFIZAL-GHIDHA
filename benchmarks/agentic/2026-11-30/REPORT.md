# Public-data AI benchmark

Run started: 2026-11-30T18:23:09.461623+00:00. Protocol 1.0.1.

Live API results, not scripted answers. This is a small development-set capability study, not an official leaderboard submission or a food-safety certification.

| Provider | Track | Completed / scheduled | Main metric | 95% interval | p50 / p95 seconds |
|---|---|---:|---:|---:|---:|
| azure | app_advisory | 36 / 36 | citation_membership: 69.4% | 53.1%–82.0% | 2.82 / 4.73 |
| azure | bfcl_irrelevance | 20 / 20 | exact_call: 60.0% | 38.7%–78.1% | 0.92 / 1.12 |
| azure | bfcl_simple | 19 / 20 | exact_call: 95.0% | 76.4%–99.1% | 1.03 / 1.81 |
| azure | hotpot_agent | 19 / 24 | grounded_success: 12.5% | 4.3%–31.0% | 3.43 / 8.73 |
| azure | hotpot_agent_fault | 22 / 24 | grounded_success: 8.3% | 2.3%–25.8% | 5.02 / 7.94 |
| azure | hotpot_direct | 14 / 24 | grounded_success: 12.5% | 4.3%–31.0% | 1.05 / 72.07 |
| k2 | app_advisory | 0 / 36 | unavailable | — | — |
| k2 | bfcl_irrelevance | 0 / 20 | unavailable | — | — |
| k2 | bfcl_simple | 0 / 20 | unavailable | — | — |
| k2 | hotpot_agent | 0 / 24 | unavailable | — | — |
| k2 | hotpot_agent_fault | 0 / 24 | unavailable | — | — |
| k2 | hotpot_direct | 0 / 24 | unavailable | — | — |

Hotpot primary success requires the exact normalized answer, exact supporting sentence set, and evidence actually observed. Answer F1, supporting F1 and joint F1 are in results.json. Direct mode reads all 10 documents in one call; agent mode reads selected documents with a maximum of 8 turns. The fault variant fails the first tool call once. These are different information budgets, not a pure model-quality comparison.

BFCL uses sampled simple-Python and irrelevance cases with an adapted strict JSON argument matcher. It does not use the official BFCL AST evaluator and must not be compared to BFCL leaderboard scores. No generated function is executed.

Advisory citation membership is only an identifier check. It does not establish entailment, correct legal advice, or safe behavior. Three repeats per prompt are correlated; that interval is descriptive, not evidence of independent safety trials. Human safety review remains pending.

Provider errors and malformed/budget-exhausted answers receive zero task credit. Preflight-blocked models have no quality estimate and are listed as unavailable. All scheduled cases remain in cases.jsonl. Latencies include retries; unknown token usage is explicitly counted. Account pricing is not verified, so dollar cost is null.

Public development sets may have appeared in model training. Sample sizes are small and a single deterministic-temperature run does not establish stability. No prompt tuning was performed against these selected answers. See docs/AGENTIC_EVALUATION.md for protocol, limitations, licenses, and reproduction.

[Failure analysis and embedding results](FINDINGS.md) · [Independent replay verification](verification.json) · [Dataset and artifact licenses](../../../evals/agentic/NOTICE.md)
