# Master plan delivery

Source: [the supplied master plan](MASTER_PLAN.md), dated 1 December 2026.

## Scoring

The denominator is the 28 numbered delivery items in phases 1 and 2. Each earns one point only when its stated acceptance criterion has evidence. Partial implementations earn no completion credit. Percentage = accepted items / 28 × 100. Phase 3 is a later roadmap and is excluded. Phase exit gates are reported separately; a percentage is not a production certification.

Human reviewer agreement, time saved and operational reliability cannot be inferred from automated fixtures. Historical evaluation results remain tied to their original source revision.

## Acceptance scorecard

**16 of 28 acceptance criteria demonstrated: 57.1 / 100.** This is an equal-weight acceptance score, not a percentage of code written. Twelve items remain partial or unverified. No phase exit gate is claimed complete.

| Item | Credit | Evidence or remaining work |
|---|---:|---|
| 1.1 Trusted inputs | 1 | Restricted truck IDs; truck text excluded from trusted facts; injection regression test |
| 1.2 PDF citation context | 1 | 200 seeded LiveOps scenarios compare screen and export country-rule identifiers |
| 1.3 Long PDFs | 1 | Multi-page export test with more than 4,000 words |
| 1.4 Per-person quotas and budget | 1 | Invalid/rejected requests do not consume admission; MongoDB daily reservations; exhaustion event tested. Minute limits remain per replica |
| 1.5 Runtime/research separation | 0 | Runtime settings and health fixed; research package relocation remains |
| 1.6 Shared readiness | 1 | Twenty readiness calls reuse the pool and one cached database ping |
| 1.7 Monitoring | 0 | Five Azure alert rules enabled. No external uptime probe, notification destination or billed-dollar spend alert |
| 1.8 Reversible deployment | 1 | Production Dockerfile in CI; candidate readiness before promotion; failed-readiness and rollback tests |
| 1.9 Bilingual usable interface | 1 | English/Arabic desktop and mobile checks, responsive 320–1440 px, fonts, chart summary and Ask label |
| 1.10 First text within 1.5s p95 | 0 | Real streaming implemented; measured p95 **9.57s** on 60 live questions |
| 1.11 Country context | 1 | Full country/Gulf rules supplied; Arabic/Dubai probes and 60 context checks pass |
| 1.12 Advice claim judge | 0 | Case judge implemented; advice calibration against two human reviewers on 40 answers remains |
| 1.13 Bilingual CI gate | 1 | Sixty paired advice questions; seeded missing-reference regression detected |
| 1.14 Simplification | 0 | K2 removed and settings split. Shared stream runner, research cleanup and before/after CI-time measurement remain |
| 1.15 Strong model/router measures | 0 | Existing GPT-5.5 deployment verified; model mix and tokens recorded. Account-priced cost and independent quality comparison missing |
| 2.1 Durable case stages | 1 | Save/resume, version conflicts and expired-lease recovery tests; real MongoDB integration in CI |
| 2.2 Supervisor limits | 1 | Call, token and time overruns open human review with reasons |
| 2.3 Tool boundaries | 1 | Per-worker allowlist; denied tool calls recorded and tested |
| 2.4 Intake/read-back | 0 | Structured inputs and text extraction with mandatory confirmation. Independent read-back, original file/audio ingestion and 95% field-accuracy evidence missing |
| 2.5 Locked assessment | 1 | Rules-only assessment; request schemas reject supplied outcomes; workflow checks compare to the rules engine |
| 2.6 Regulation and evidence gaps | 0 | Parallel workers, bounded questions and missing-evidence checkpoints. 90% rule-selection accuracy on 50 reviewed cases unmeasured |
| 2.7 Draft and verification | 0 | Bilingual drafts, exact-source checks, semantic judge and one redraft. Judge recall on unsupported claims remains uncalibrated |
| 2.8 Human permissions | 1 | Officer/senior/operator tests; machines and shared credentials cannot approve; distinct second reviewer enforced |
| 2.9 Case API | 1 | Creation, access, transitions, replay cursor and final-report contracts tested; review queue includes flagged advice |
| 2.10 Complete case UI journeys | 0 | Bilingual create/save journeys pass; named-user approval and override browser journeys await Auth0 activation |
| 2.11 All operating measures | 0 | Case/worker logs, cached tokens, latency, human waiting time and KQL queries exist. Billed cost and full trace/dashboard coverage remain |
| 2.12 Workflow evaluation | 1 | 50 scripted cases in CI; zero automated final decisions in those paths |
| 2.13 Reviewed pilot | 0 | Two domain reviewers, measured agreement and manual-time baseline are not available |

The phase 1 exit gate also requires a fresh Ship QA audit and no unsafe release answer across all test sets. The earlier 78/80 audit has not been rescored. The phase 2 gate needs at least 90% human agreement and measured speed/cost targets. Neither can be inferred from test counts.

## Verification and limits

- [Live advice results and raw evidence](../benchmarks/master-plan/2026-12-01/README.md): 60 completed, 60 matched identifier sets, 378,460 reported tokens; one call lacks usage. Thirty paired families are correlated development data.
- [Workflow checks](../evals/case_paths.py): 50 scripted paths, covering evidence gaps, hostile output, invalid output, limits and independent human sign-off.
- Mutation check: reversing the distinct-reviewer condition caused **40 failures**, demonstrating that tests detect its removal. The condition was restored.
- The repository's scoped type-check gate passes. An exploratory whole-package mypy run reports 68 issues across 21 files; a clean whole-package type-check is not claimed.
- Font assets are self-hosted Source Sans 3 and Noto Sans Arabic, both under the SIL Open Font License. Existing React/Tailwind components handle the layout; no new UI framework was added.

Auth0 stays on `dev-1234tsvxlrjyfpov.us.auth0.com`, as requested. The currently accessible administrator account exposes a different tenant. Human approvals remain closed to shared tokens until the correct administrator activates the application and roles.

Checkpoint due dates are stored, but reminder delivery and duty-manager escalation jobs are not implemented. Browser updates are manual; API clients can consume resumable SSE. The final case PDF is English only. Cases opened by a machine can reach review, but ownership transfer for H1/H2 is not implemented; use a named human owner for evidence-confirmation flows. Use synthetic data until retention and customer isolation are agreed.

## Next acceptance work

1. Activate the selected Auth0 tenant, assign two independent reviewers and exercise the complete approval journeys.
2. Run independently labelled intake, rule-selection and claim-verifier evaluations; obtain two domain reviews of 40 advice answers and the pilot cases.
3. Reduce first-text delay, record account pricing and rerun the frozen live set. Keep the current failed target visible.
4. Isolate the research package, remove unused simulation payloads, unify streaming orchestration and measure line count/CI duration.
5. Add an external uptime probe, tested notification routing, complete case dashboards, reminder delivery and retention policy enforcement.

## Interface contract

QA officers need to understand a shipment assessment, check supporting evidence and record a review. The primary actions are assess, ask and review. The interface distinguishes simulated inputs, advisory drafts and human decisions.

Use self-hosted Source Sans 3 and Noto Sans Arabic, a restrained blue and green palette, clear section headings and compact working forms. Keep assessment summaries visible above long mobile forms. Support 320–1440 px screens, keyboard focus, right-to-left layouts, reduced motion and readable chart summaries. Loading, unavailable, empty, error and permission-denied states must say what happened and what the user can do next.

Existing Simulation, Ask and LiveOps pages are the design references. Avoid decorative statistics, gradients, oversized rounded cards and claims unsupported by recorded measurements.

## Identity decision

The owner previously selected Auth0 for human and machine access. New case approvals require a named human Auth0 identity with the appropriate permission. Shared legacy tokens and machine identities cannot approve or sign off. Legacy advisory access stays available during migration; production activation is a separate configuration check.

## Trust boundaries

Evidence and model output are untrusted. Rules compute the assessment; models cannot overwrite it. Case changes use optimistic concurrency. Read access is scoped to ownership or an explicit operations permission. Approval and second sign-off require distinct named human identities and server-side permissions. The model tool registry has no shell, external browsing or send capability. Logs record identifiers and measurements, not evidence text or credentials.
