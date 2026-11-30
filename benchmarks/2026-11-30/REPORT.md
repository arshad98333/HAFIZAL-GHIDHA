# Engineering benchmark

Measured UTC: 2026-11-30T17:47:21.021495+00:00

Source commit: `62c772cb761c91736b691418bcc1ea0a7a2ebde6`; dirty working tree: **True**.
Source manifest SHA-256: `9e7b631bddc5e0145913bf1e3f8d7342c1ee3c9a94d3c18c952910744324127f`.

Runtime: Python 3.14.3, Windows-10-10.0.19045-SP0.

| Cohort | Passed / total | p50 ms | p95 ms | max ms |
|---|---:|---:|---:|---:|
| artifact_goldens | 5 / 5 | 0.0128 | 0.0177 | 0.0177 |
| retrieval_ar | 1 / 3 | 2.4212 | 2.6937 | 2.6937 |
| retrieval_en | 3 / 3 | 3.6521 | 3.6679 | 3.6679 |
| rule_goldens | 91 / 91 | 0.0153 | 0.2099 | 0.217 |
| simulation_matrix | 5760 / 5760 | 3.6994 | 4.85 | 11.274 |

Engineering regressions pass: **True**.
Retrieval capability probes pass: **False**.

These are software regression and retrieval measurements, not model accuracy, legal validity, production network latency or a Hub71 endorsement.
Simulation timings include one in-process HTTP request plus one direct deterministic replay; sequential, one warm-up, no concurrency or paid models.
Each golden is timed once. Nearest-rank p95; small cohorts are diagnostic, not stable latency estimates. No timing-based pass threshold.
The matrix is exhaustive only over the declared categorical axes, three fixed seeds and four flag combinations. It is not all possible inputs.

## Failures

- `ar-thaw`: AssertionError: missing ['GCC-EDGE-013']; retrieved ['GCC-EDGE-015']
- `ar-sentinel`: AssertionError: missing ['GCC-EDGE-001']; retrieved ['GCC-EDGE-015']

## Not measured

- Live K2/Azure answer quality, hallucination rate, tokens and cost (scripted responses are not model evaluations).
- Independent legal/food-safety expert approval and sealed holdout performance.
- Real MongoDB durability, cloud identity, deployment, GPU training and IoT ingestion.
- Production load, distributed rate limits, cold starts, network latency and browser accessibility certification.

See `docs/EVALUATION.md` for release criteria, review findings and reproduction commands.
