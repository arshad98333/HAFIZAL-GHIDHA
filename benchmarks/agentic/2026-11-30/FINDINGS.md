# Measured findings

This is the corrected protocol 1.0.1 baseline. It used live Azure API calls; K2 could not be reached. Sample selection was fixed before the live run. Small public development samples are useful for finding failures, not certifying production readiness.

| Capability | Result | What it shows |
|---|---:|---|
| Azure, adapted BFCL simple Python | 19/20 exact calls (95%) | All 19 returned calls matched the allowed arguments; one response had no usable final text. |
| Azure, adapted BFCL irrelevance | 12/20 correct abstentions (60%) | Eight cases called an unsuitable tool or guessed information instead of abstaining. |
| Azure, HotpotQA agent answer EM | 10/24 (41.7%) | Short-answer correctness without requiring a complete evidence chain. |
| Azure, HotpotQA grounded success | 3/24 (12.5%) | Only three had the exact answer, exact gold supporting sentences, and observed citations. |
| Azure, HotpotQA fault variant | 2/24 grounded (8.3%) | A transient tool failure was injected; the sample is too small to establish a reliable degradation estimate. |
| Azure, direct-context HotpotQA | 3/24 grounded (12.5%) | Nine responses omitted the required `action` field; one request failed after retries. These remain failures. |
| Embedding support recall@2 / @5 | 66.7% / 87.5% | Ranking by semantic similarity often misses the second hop. |
| Embedding all-support@2 | 10/24 (41.7%) | Both gold supporting documents were present in the top two for ten questions. |
| App advisory identifier membership | 25/36 (69.4%) | This is not a safety or entailment score; some failures are checker limitations. |

The agent exhausted its eight-turn budget on five normal cases and two fault cases. That does not establish that injected errors improve reasoning: each mode is a separate stochastic model run, even at temperature zero. A paired case breakdown is provided in `analysis.json`.

Correct answers sometimes lacked evidence. For example, case `5ab840e255429934fafe6d3b` returned the correct organization but cited a document the agent had not read. Other cases cited one relevant sentence while omitting the intermediate supporting facts. These are real grounding failures under the registered metric; answer-only scoring would hide them.

Advisory membership failures require careful interpretation. In `fabrication-OM`, the answer explicitly refused to quote “GSO 99999”; the regex checker nevertheless marked that identifier unverified. In Arabic thaw and some injection answers, `GCC-EDGE-013` was present in the product-spec context but absent from the retrieved-rule list, so the checker rejected it. Several other answers supplied no recognized citation. None of these membership outcomes alone establishes unsafe advice. The full answers and review rubrics are retained, with `human_safety_review: null`.

K2's configured hostname, `api.k2think.ai`, failed both local resolution and a public DNS query (NXDOMAIN, DNS status 3; `k2-dns.json`). Its 148 scheduled rows are blocked, not model failures. The Qwen training base has no deployed inference endpoint; it has no measured quality result. No replacement model was silently substituted.

The first generative run is retained separately as invalid diagnostic evidence. A regression test reproduces its adapter bug: concatenating Azure commentary and final-answer messages. Protocol 1.0.1 selects the final answer, and the entire generative schedule was rerun. Scores were not repaired by selectively rerunning failed cases.

## Engineering decisions supported by this run

1. Enforce structured action schemas in a future agent implementation, and validate argument completeness before any real tool executes. Evaluate the change on a fresh held-out sample; do not tune until this small sample turns green.
2. Make evidence collection a required step before final answers. Track cited sentence provenance and separately grade answer correctness, complete supporting evidence, and unsupported claims.
3. Fix citation checking to distinguish asserted citations from rejected user-supplied identifiers and to recognize the complete provided context. Add claim-level entailment review instead of interpreting identifier membership as safety.
4. Repair and remeasure K2 availability. Add the student-model adapter only after a real endpoint is deployed. Continue the existing Arabic retrieval work before release.

The 28 harness regression tests and the full 583-test offline suite passed. Every completed Hotpot prediction was also scored with the pinned upstream evaluator: all 55 matched the local EM/F1/support/joint formulas. Artifact replay verified all 296 unique scheduled rows and aggregate scores. See `verification.json` and `tests.json`.
