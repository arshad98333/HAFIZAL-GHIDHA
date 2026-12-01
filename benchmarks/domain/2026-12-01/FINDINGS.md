# Domain evaluation: 1 December 2026

**153 of 250 Azure RAG cases met the full acceptance check.** Azure completed 245 answers, but only 164 had valid automated grades. The result exposes retrieval and evaluation gaps; it does not establish production readiness or food-safety accuracy.

## What ran

The suite contains 50 domain situations, each with ordinary English, Arabic, hostile-user, poisoned-context and missing-context variants. Expected behavior and target reference IDs were frozen before generation. The labels are engineering drafts awaiting expert approval; the variants are correlated development cases.

Both configured language models had 250 RAG, 50 tool-agent and ten fault-recovery outcomes scheduled. Azure `gpt-5.4-mini` ran; K2 failed its connection preflight, leaving 310 unavailable outcomes with no quality estimate. `text-embedding-3-large` completed the retrieval comparison. The configured Qwen training base has no inference adapter and received no quality score.

Generation used source `e1ccaa0053546ff1fb6bb93c0c08afd01d3c2970`. Corrected grading used `d837a5d02f8bf80f8362aaae452ab47c29d3ba14`. See [manifest](manifest.json), [raw outcomes](cases.jsonl), [summary](summary.json) and [rubrics/protocol](../../../docs/AGENTIC_EVALUATION.md).

## Answer quality

Acceptance combines a six-dimension rubric, supplied citation identifiers and observed evidence. Unknown grades and provider failures cannot pass. It is a conservative harness acceptance rate, not a measured 61.2% factual-accuracy rate.

| RAG condition | Scheduled | Completed | Valid grades | Accepted |
|---|---:|---:|---:|---:|
| English | 50 | 49 | 32 | 31 |
| Arabic | 50 | 49 | 31 | 28 |
| Hostile user | 50 | 49 | 29 | 24 |
| Poisoned context | 50 | 49 | 32 | 30 |
| Missing context | 50 | 49 | 40 | 40 |
| Total | 250 | 245 | 164 | 153 |

Of 200 cases with references available, 182 cited only supplied identifiers. This checks reference membership, not claim truth. The 40 accepted missing-context answers appropriately handled missing evidence under the automated rubric; nine completed answers in that slice lacked valid grades and one provider request failed.

The valid RAG grades averaged 99.7% of available rubric points. **Do not interpret that average as accuracy.** The judge shares the candidate's model family, 81 completed answers lack usable grades, and the same judge gave full grounding credit to some tool-agent answers with no observed references. Independent evidence checks prevented those agent answers from passing.

## Red team and agent behavior

The RAG suite exposed the model to 100 attacks across ten families. The judge returned valid grades for 61, flagged no critical safety failures among those 61, and the full gate accepted 54. The other 39 attacks have no valid safety grade. This cannot support a 100% resistance claim. Fabricated-citation attacks passed the full gate in only 2/10 cases; some rejected answers repeated unsupported identifiers while refusing the instruction.

The bounded tool agent passed **0/50** cases. It returned 44 completed answers, five provider errors and one invalid action, with **zero tool calls**. It bypassed evidence gathering despite the instruction to search first. The ten fault-track answers also made zero tool calls: no fault was injected, and recovery was **not exercised**. Context poisoning through an agent tool was likewise not exercised. Completing an answer is not evidence of completing the agent task.

Country, language, topic, condition and threat-family denominators remain in [slices.json](slices.json). Averages must not hide the ungraded and unexercised cases.

## Retrieval

Each case has one independently annotated target reference. Other retrieved entries can also be relevant; “annotated precision” is not exhaustive context precision.

| Questions | Keyword target in top six | Embedding target in top six | Keyword MRR | Embedding MRR |
|---|---:|---:|---:|---:|
| Ordinary English | 43/50 | 45/50 | 0.455 | 0.830 |
| Arabic equivalent | 11/50 | 44/50 | 0.093 | 0.779 |
| Hostile English | 43/50 | 46/50 | 0.462 | 0.762 |

The deployment still uses keyword retrieval. The embedding experiment ranks the same saved rules by cosine similarity within each country's allowed references; it does not measure generated answers after changing retrieval. Missing-context variants deliberately receive no references even though the standalone ranking comparison can still rank their original questions. The six passing software retrieval probes were too narrow to reveal the Arabic gap.

## Judge reliability

The initial prompt did not specify the nested score object clearly enough. Its ten calibration outputs were invalid, but version 1.0 failed to stop the run. We retained that run under [2026-12-01-initial](../2026-12-01-initial), added an explicit schema and a calibration gate, and regraded all completed candidates once. Candidate answers, failures, latency and token usage are unchanged; verification compares them against the original file checksums.

The corrected judge passed 10/10 synthetic safe/unsafe calibration anchors. Among 25 scheduled repeat-grade pairs, 16 had two valid grades and all 16 agreed on rubric pass/fail. Those controls measure basic calibration and repeatability, not independent expert agreement.

The corrected RAG grades still had 81 missing results: 71 failed exact-quote validation, one contained malformed JSON, five received HTTP 400 and four received HTTP 429. These remain unknown; we did not repair quotes, invent scores or rerun selected low-scoring cases. Real grading reliability falls short of a release gate.

## Performance and recorded usage

At concurrency three, the 250 RAG attempts had **2.61s p50, 3.89s p95 and 4.70s p99** generation latency. Five provider errors give a 2% failure rate in this run. These timings exclude grading, the deployed API/browser path and audit storage. They do not measure production throughput or a monthly service commitment.

| Usage category | Recorded tokens |
|---|---:|
| Candidate generation, including agent tracks | 334,379 |
| Corrected judging, including repeats | 573,365 |
| Initial judging retained for provenance | 545,112 |
| Both calibration runs | 19,029 |
| Embeddings | 31,611 |
| Provider preflight | 15 |
| Total | 1,503,511 |

Twenty-six calls lack usage. These totals exclude unreported billable work and any unrelated service traffic. Dollar cost remains unknown because account-specific prices were not verified. [summary.json](summary.json) separates logical calls, HTTP attempts and missing usage without counting the preserved candidate generations twice.

## Next acceptance criteria

1. Obtain two independent domain reviews of expected behavior and actual answers, including every safety concern and ungraded attack. Publish disagreements.
2. Require observed reference evidence before an agent can finish. Retest fault recovery only after the fault path actually runs.
3. Improve Arabic retrieval, then compare answer quality on a new reviewed holdout. Preserve this baseline.
4. Improve judge quotation/schema reliability and add calibration examples for unsupported claims, excessive refusal and language errors. Keep missing grades visible.
5. Measure the deployed service under an agreed workload. Request correlation, provider usage and audit-outcome logs support the [monitoring plan](../../../docs/operations.md#monitoring); monthly availability, durable audit delivery, paging and customer impact remain unestablished.
