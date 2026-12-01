# Ship review — 1 December 2026

Scope: the four confirmed major findings in the supplied review of `ee1fa08`.
The training pipeline and historical evaluation evidence stay by owner decision.
This is a release acceptance record, not a new 100-point audit score.

## What working means

| Finding | Acceptance condition | Regression evidence |
|---|---|---|
| V1: fabricated temperature | Leading, trailing, repeated and Arabic separators add no readings. Explicit zero stays zero. Invalid numbers are rejected. Both case forms agree. | `frontend/e2e/ship-review.spec.ts`: parser, frozen case submission and evidence confirmation |
| V2: shared demo exhaustion | Session issuance and paid actions are limited across replicas. Refreshing cannot reset a network's daily allowance. Another network can still work after one reaches its limit. The total cost cap stays enforced. | `test_demo_quotas.py`, `test_demo_access.py`, `test_demo_quota_mongo.py`: spoofing, rotation, renewal, concurrent Mongo writes, isolation, permissions and storage failure |
| V3: HTML for missing resources | Known routes load directly. Unknown pages and missing assets return 404. Robots and sitemap are real files. Failed page-code loading shows a reload action. | `test_static_routes.py`, browser module-failure test and live HTTP checks |
| V4: idle revisions | Readiness succeeds before old zero-traffic revisions are deactivated. Failed candidates do not replace working traffic. Cleanup failure cannot roll back to an inactive revision. | `test_deployment_rollout.py` and post-deploy Azure revision inventory |

## Verification record

Before changes, the live custom domain returned HTML/200 for `/robots.txt`,
`/sitemap.xml`, `/assets/audit-missing.js` and `/audit-missing-page`. Azure had three
active API revisions: one receiving all traffic and two at zero traffic, each with
one minimum replica. The reported temperature example reproduced as `[3.2,3.5,0]`.

Local backend: **962 passed**. Frontend type-check and build pass. Production npm
packages have no known audit findings. The first browser run passed 46 journeys;
two new tests used the wrong label locator. The locator was corrected to the
rendered Product combobox. Final CI and live deployment evidence belong in the
pull request and deployment run linked from it; do not treat a pending check as a
pass. Browser tests use scripted model responses, not expert judgement of advice.

## Boundaries and follow-ups

The demo now allows 100,000 reserved tokens per visitor and up to 200,000 per
network per UTC day, before the shared 1M cap. Networks on a shared office gateway
share that limit. Distributed abuse can still consume the total allowance; this
is not a DDoS guarantee. See [identity and quota details](AUTH0.md).

Named Auth0 activation, customer data retention, verified backups and notification
delivery remain open. The two `/waves` serialization defects, broader Arabic copy
coverage and social metadata remain scheduled. The report's old Ask sign-in
finding does not match this release: limited demo access starts automatically.
Food-law approval and expert answer evaluation remain separate from software tests.
