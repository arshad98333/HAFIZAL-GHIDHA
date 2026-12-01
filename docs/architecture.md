# Architecture

The deployed app combines a React/TypeScript frontend on Azure Static Web Apps with a FastAPI container on Azure Container Apps. The API shares its Python domain code with the evaluation harness and batch CLI.

![System architecture](../frontend/public/architecture.svg)

The diagram includes the implemented Auth0 design. Tenant activation is pending; the current deployment issues limited visitor credentials automatically. See [identity setup](AUTH0.md).

## Request flow

1. A user selects a synthetic shipment scenario. FastAPI applies temperature, expiry and sensor-integrity rules and returns the disposition with a rule ID.
2. For advisory questions, the API checks access permissions, supplies the selected country's full reference set and routes to the configured fast or strong Azure model. K2 has been removed from the runtime.
3. The API checks citation identifiers, attempts an audit write to MongoDB and returns events over SSE. Identifier matching cannot establish whether a claim is correct.

Simulation runs without a model or database. Human staff retain shipment-release authority.

The API gives each request a correlation ID and logs retrieval time, Azure provider attempts/usage, stream completion and audit-write outcome. Azure collects these metadata events in Log Analytics. A 200 response can still contain failed advice; dashboards must inspect the semantic outcome. [Queries and alert plan](operations.md#monitoring)

## Design decisions

| Choice | Alternative | Reason and cost |
|---|---|---|
| Deterministic Python rules | Model-generated dispositions | Repeatable outcomes and testable precedence; experts must maintain thresholds |
| Full country context | Vector database | Avoid retrieval misses over a small reference collection; larger prompts cost more tokens |
| Code supervisor and bounded workers | Free-form agent conversation | Explicit stages, limits and human checkpoints; more calls and slower drafts |
| FastAPI and a shared domain package | Separate JavaScript backend | One implementation for API, CLI and tests; CPU-heavy jobs need separate workers |
| Auth0 with endpoint scopes | Custom password storage | Standard human and machine flows; tenant setup and availability remain dependencies |
| SSE | WebSockets | One request followed by progress and an answer; proxies still need timeout handling |
| Container Apps and Static Web Apps | AKS | Less infrastructure to operate for this workload; cold starts and platform limits remain |
| MongoDB audit documents | Relational workflow | Flexible request traces; current writes are best effort and need stronger delivery guarantees for a pilot |

## Saved cases

`domain/cases.py` owns stages and human actions. `api/case_service.py` supervises Intake, Regulation, Evidence-gap, Drafting and Verifier workers; Assessment is deterministic code. `CaseStore` persists checkpoints with version checks and a renewable-by-resume execution lease. Regulation and gap checks run together. No worker can set a final decision.

Cases allow eight worker calls, three per worker, 25,000 tokens and 60 seconds of cumulative machine time. An unresolved token reservation stays charged after a failed call. Evidence confirmation and missing evidence pause the case; approval always requires a named human. Holds, rejections, overrides and verification failures require a different senior reviewer. The final English PDF reads the stored record, rather than accepting a client-supplied decision.

This delivery accepts structured values and pasted text/transcripts. Image OCR, audio transcription, timed reminder delivery, customer retention agreements and Auth0 tenant activation remain outstanding. The browser refreshes saved cases on demand; resumable SSE is available to API clients. See the [master-plan scorecard](IMPLEMENTATION.md).

## Code map

| Directory | Responsibility |
|---|---|
| `cold_chain/domain` | Rules, simulation, retrieval and evaluation gates |
| `cold_chain/api` | Request validation, authentication, streaming and reports |
| `cold_chain/adapters` | Model providers, MongoDB and training boundary |
| `cold_chain/cli` | Batch stage orchestration |
| `frontend/src` | English/Arabic interface and engineering case study |
| `evals`, `tests`, `benchmarks` | Harnesses, regression tests and historical evidence |

## Before a customer pilot

Obtain expert approval for the rule corpus, improve Arabic retrieval and grounded answers, and implement authenticated sensor ingestion. Shared rate limits, audit delivery guarantees and customer isolation also need work. The [250-case domain evaluation](../benchmarks/domain/2026-12-01/FINDINGS.md) and [public-data baseline](../benchmarks/agentic/2026-11-30/FINDINGS.md) identify current gaps.

[Operations and security boundaries](operations.md) · [Research pipeline](../RESEARCH.md)
