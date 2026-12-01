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

The fix passed **962 backend tests**, **50 desktop/mobile browser journeys** and
**3 MongoDB integration tests**. Frontend type-check, production build, dependency
audits, deterministic release checks and all 11 required GitHub checks passed in
[PR #18](https://github.com/arshad98333/HAFIZAL-GHIDHA/pull/18).
Browser tests use scripted model responses, not expert judgement of advice.

The API deployed and retired the old revisions. Azure rejected the first website
upload because it treats `/simulation` and `/simulation/` as duplicate routes.
The redundant redirects were removed and a normalized-route uniqueness check was
added. Final custom-domain and deployment evidence is recorded in the follow-up
pull request; an unsuccessful upload does not count as a deployed website fix.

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
