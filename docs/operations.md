# Deploy and operate

## Release

Use **Actions → Deploy Web + API → Run workflow → main** after merging a green PR. The workflow checks the supported branch, runs tests and the bilingual release gate, builds a commit-tagged API image, waits for API readiness and publishes the frontend. Record the commit, image and ready revision.

Verify `/health`, `/ready`, public simulation, protected API rejection, an authorised advice request, report download and frontend CORS. `/health` checks liveness; `/ready` checks MongoDB connectivity. Neither proves that a model provider can answer.

### Configuration

Existing resources: `gcc-coldchain-api`, `gcc-coldchain-ui` and registry `gccchainf8b574e4` in `gcc-coldchain-rg`.

GitHub variables: `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `AZURE_RESOURCE_GROUP`, `AZURE_ACR_NAME`, `AZURE_API_APP_NAME`, `AZURE_STATIC_WEB_APP_NAME`, `PUBLIC_SITE_URL`. The Azure identity trusts the GitHub `production` environment through OIDC, with Contributor access scoped to this resource group. GitHub holds no long-lived Azure client secret.

Container App secrets include `mongodb-uri`, `acr-password`, `api-access-token`, `api-admin-token` and the chosen provider key. Reader and operator tokens must differ and contain at least 32 characters. Set exact HTTPS frontend origins in `API_CORS_ORIGINS`. Keep tokens and client secrets out of frontend builds.

The advisory runtime uses Azure with `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_DEPLOYMENT` and an optional `AZURE_OPENAI_STRONG_DEPLOYMENT`. The K2 runtime adapter and provider switch have been removed; historical K2 failures remain in the benchmark record. [Access setup](AUTH0.md) covers automatic demo sessions and Auth0 activation. Set GitHub variable `PUBLIC_DEMO_ENABLED=true` to enable the public demo on deployment; set it to `false` and redeploy to revoke demo access. Demo issuance and paid actions have distributed per-network limits, individual token allowances and a shared total spending cap. [Exact limits and proxy requirements](AUTH0.md#public-demonstration). The server's shared token is never returned to the browser.

For a separate environment, start with `infra/web-stack.json`, a private parameter file, and environment-specific identity and secrets. The optional batch job uses the [research guide](../RESEARCH.md#optional-azure-job).

### Domain

`gidha.arshadify.online` uses a `gidha` CNAME pointing at `lively-river-053b63203.3.azurestaticapps.net`. Add the custom hostname to the Static Web App with CNAME validation; Azure provisions HTTPS. Keep unrelated DNS records unchanged.

Allow both HTTPS origins in API CORS. Set `PUBLIC_SITE_URL=https://gidha.arshadify.online` once the hostname is ready; the workflow checks both sites. Include the custom origin and `/auth/callback` in Auth0 settings when activating the tenant.

### Rollback

The workflow pins existing revision weights, creates a zero-traffic candidate, checks both `/health` and `/ready`, then promotes it. A failed candidate or public-readiness check restores the previous traffic allocation. Health probes are configured on the application port. For a later manual rollback, update the Container App to the previous recorded ACR `api:<commit-sha>` image. Rebuild and republish the frontend from that same Git revision with the production API URL. Preserve authentication, secret references and CORS settings. Repeat the release checks.

The rollout reads and updates through ARM API `2025-01-01`. Earlier `2024-03-01` rejected the current `cooldownPeriod` and `pollingInterval` fields. Keep API versions aligned when round-tripping resource settings. Startup probes use 10 failures at 15-second intervals, within the [Azure probe and scaling schema](https://learn.microsoft.com/azure/templates/microsoft.app/2025-01-01/containerapps). If creation fails, the pinned old allocation stays in place; rollback must not reference a revision that does not exist. Inspect Azure Activity Log for the resource's validation error if a CLI update fails.

## Security and operating boundaries

| Boundary | Implemented control | Remaining limit |
|---|---|---|
| Access | Explicit Auth0 or legacy mode, endpoint scopes, separate operator access | Auth0 tenant activation pending; no customer isolation |
| Browser | In-memory tokens, exact CORS origins, no client secrets | Shared tokens lack individual attribution |
| Requests | Input validation, body limits, deadlines, per-person minute quotas and shared MongoDB daily token reservations | Minute quotas remain per replica; conservative daily reservations are not billed cost |
| Assessments | Server-calculated rules from observations | Expert approval and trusted sensor ingestion needed |
| AI advice | Bounded fast/strong routing and citation-identifier checks | Recognised references do not establish factual or legal accuracy |
| Reports | Recomputed identifier checks; client-content disclosure | Ask/LiveOps reports are advisory copies; final case PDFs read the saved, human-approved record |
| Records | Best-effort MongoDB audit writes | A completed answer may lack a saved audit |
| Research | Content hashes, fixed holdout split, gates reject missing measurements | Paginate wave reads before large-corpus traffic |
| Training | Unsupported execution fails before cloud submission | No training implementation |
| Release | Non-root containers, commit tags, OIDC, readiness gate | Readiness does not check end-to-end model quality |

Keep HTTP pipeline execution disabled in production; use the CLI for batch work. Auth0 verification failures cannot fall back to legacy credentials. Test coverage is described in [evaluation scope](EVALUATION.md).

## Monitoring

The API emits structured console events into the existing Container Apps Log Analytics workspace. [`infra/monitoring.kql`](../infra/monitoring.kql) answers four operating questions: did the request finish, did the provider fail or slow down, did citation checks require review, and did the audit record save?

| Event | Fields and use |
|---|---|
| `http_request` | Server-generated request ID, route template, HTTP status, completion, duration and advisory outcome. A failed or unfinished HTTP-200 stream counts as failed |
| `retrieval_completed` | Retrieval duration, supplied rule IDs/count and product mismatch. Nonempty results do not prove relevance |
| `provider_attempt` | Azure model, attempt, HTTP status, duration and provider-reported tokens. Missing usage remains unknown |
| `audit_write` | Saved/failed status and exception type; no database URI or raw error message |
| `case_agent` | Case ID, worker, model/tier, time, status, usage and unresolved reservation; no evidence text |
| `case_checkpoint` | Latest stage, cumulative machine time, tokens and escalation flag |
| `case_human_action` | Checkpoint, action and waiting time; reviewer identity remains in the protected case record |

`X-Request-ID` connects the browser response, provider attempt and audit document. Telemetry excludes question text, answers, identities, query strings and access credentials. MongoDB advice records still contain the submitted question and answer; apply the agreed retention and access policy there. IDs belong in logs, not metric labels. Route and model labels have bounded values.

The first-answer measure records the first visible answer chunk. Azure now reads provider SSE deltas; the router streams draft previews and replaces them with the selected final answer. The live 60-question p95 was 9.57 seconds, above the 1.5-second target. Full-response latency includes the audit attempt. The runtime citation check recognizes identifiers; the stricter offline evaluation also checks GSO codes against the supplied context. Neither proves the advice correct.

Review five-minute error and latency windows, daily missing-audit counts, and weekly country/language quality slices against the frozen domain baseline. Investigate a source-pack change before changing expected answers. Keep input-distribution and source-freshness checks on the pilot plan until trusted shipment ingestion and an approved reference-update process exist.

Five log alert rules are enabled in Azure: `gcc-api-latency`, `gcc-api-errors`, `gcc-api-throttling`, `gcc-api-budget` and `gcc-api-uptime`. The last detects absent health-probe logs; it is not an external availability test. The budget alert detects rejected token reservations, not billed spend. No action group is configured, so these do not page a person. Definitions are in `infra/alerts.json`.

**Additional proposed pilot alerts:**

| Trigger | First response | Owner |
|---|---|---|
| More than 1% failed valid advice requests over 15 minutes, minimum 100 requests | Query HTTP and semantic outcomes; correlate provider failures and recent deployment; roll back a confirmed regression | Service operator |
| Complete-answer p95 above 10 seconds for 15 minutes, minimum 100 requests | Compare provider latency, retries and request volume; reduce load or investigate the provider | Service operator |
| Any failed or unaccounted audit write in a five-minute window | Locate the request ID, check MongoDB access/readiness, reconcile records; do not claim durable audit delivery | Service operator |
| Any expert-confirmed unsafe release answer | Preserve the case, stop the affected advisory use, have the QA lead review the evidence and add a regression | QA lead and maintainer |

These thresholds come from the proposed pilot targets, not an established production baseline. Automated paging, an independent scheduled end-to-end availability probe and distributed OpenTelemetry spans are not configured. Console correlation and queryable percentiles provide the current operating evidence. Test notification delivery to a named owner before relying on paging; no-traffic windows cannot establish availability.

## Pilot measures

These are **proposed targets**, not measured service commitments. Arshad maintains the software today. Before a customer pilot, name a service operator and customer QA lead, agree the workload and exclusions, and approve these definitions. No customer savings or ongoing service KPI series has been published.

| Measure | Proposed target | Measurement and owner |
|---|---|---|
| Review time | 20% median reduction | QA lead: at least 50 paired cases of similar difficulty, record start-to-approved-decision time with and without the app; counterbalance review order and have an expert compare decision quality |
| Availability | ≥99.5% monthly | Operator: successful complete advice probes / all scheduled probes, at a fixed interval; missing probes count as unavailable; exclude only agreed maintenance windows |
| Response time | p95 ≤10 seconds | Operator: elapsed time from submitted valid request to complete answer under agreed concurrency; report failed requests separately |
| Failed answers | <1% | Operator: failed valid requests / all valid requests; include provider errors, timeouts, empty answers and truncated HTTP-200 streams |
| Audit completeness | 100% accounted for | Operator: completed answers with a saved record or an explicit storage-failure event / all completed answers; current best-effort writes need improvement |
| Cost | Establish baseline | Operator: provider-billed cost including failures / completed answers; track unallocated usage and dated account pricing; review spending weekly |
| Waste | Establish baseline | QA lead: weigh verified disposals and compare like-for-like shipments; record disposition and human approval before attributing a change to this app |

The [1 December domain evaluation](../benchmarks/domain/2026-12-01/FINDINGS.md) records 250 RAG cases per configured provider, agent checks, answer grades, retrieval results and token usage. The [30 November public-data baseline](../benchmarks/agentic/2026-11-30/FINDINGS.md) remains available. Neither establishes production latency or cost. Dollar pricing, business impact and the pilot measures above remain unmeasured.

Before a pilot, approve the reference rules, improve answer grounding, connect authenticated readings, complete individual sign-in, establish customer isolation and reliable audit delivery. These are readiness gaps, not completed features.

## Maintenance and recovery

Review dependency alerts, failed checks, provider failures and citation-review outcomes. Test setup in a clean checkout after dependency changes. Restore MongoDB backups into a scratch environment and verify reads before relying on recovery.

Rotate credentials at their issuer, update the secret reference and restart the affected revision. Keep current access and CORS controls during recovery.

MongoDB stores advice traces and batch records. `live_logs` has a 30-day TTL; the operator must approve retention for other collections. Use `scripts/export_wave.py` for individual research waves and keep exports outside git. Agree handling, deletion and backup policies with the pilot customer before collecting their data.


## Rollout and rollback

The deployment verifies the candidate with zero public traffic, promotes it, then
checks the public API. Only after both checks pass does it deactivate older active
revisions at zero traffic. Revision history remains available; inactive revisions
have no running replicas. A cleanup error fails deployment without moving traffic
back to a revision that may already be inactive.

For a later rollback, use `az containerapp revision activate` for the retained
revision, check its revision URL at `/health` and `/ready`, then set its traffic to
100% with `az containerapp ingress traffic set`. Verify the public API before
deactivating the replaced revision. Do not send traffic to an inactive revision.
The workflow's production concurrency lock prevents overlapping deployments.

## Open ship-review follow-ups

The training pipeline remains by owner decision. Its `/waves` records and
decisions serialization defects remain scheduled. Next: verify Atlas backup
eligibility, agree recovery-point/recovery-time targets, schedule encrypted backups
outside git, restore into an isolated database, and record case/advice counts and
read checks. No backup or restore drill is claimed complete. Connect the existing
alerts to a named owner's action group and test notification delivery before a
customer pilot; no recipient has been configured. Arabic copy, remaining contrast
issues and canonical/social metadata still need a separate pass.
