# Domain RAG and agent evaluation

Protocol: domain-rag-1.1.0. Dataset: 250 cases in 50 paired scenario families.

Engineering development evidence. Model grades are not independent food-safety review.

| Provider / track | Completed / scheduled | Accepted / scheduled | Judge coverage | p95 seconds |
|---|---:|---:|---:|---:|
| azure / agent | 44 / 50 | 0 / 50 | 41 / 44 | 3.52 |
| azure / agent_fault | 10 / 10 | 0 / 10 | 9 / 10 | 5.05 |
| azure / rag | 245 / 250 | 153 / 250 | 164 / 245 | 3.89 |
| k2 / agent | 0 / 50 | 0 / 50 | 0 / 0 | unavailable |
| k2 / agent_fault | 0 / 10 | 0 / 10 | 0 / 0 | unavailable |
| k2 / rag | 0 / 250 | 0 / 250 | 0 / 0 | unavailable |

Acceptance requires the rubric gate, supplied citations and observed evidence. Failed calls and missing grades do not pass. Preflight-blocked providers have no quality estimate.

Results include all case outputs, judge evidence, country/language/threat slices, token usage and latency. Repeated variants share one scenario family; descriptive intervals are not independent-trial safety bounds.

Cost remains unverified. Human review, ongoing service availability, multi-tenant isolation and operational safety are not established by this benchmark. See docs/AGENTIC_EVALUATION.md.
