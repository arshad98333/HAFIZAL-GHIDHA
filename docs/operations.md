# Deploy and operate

## Release

Use **Actions → Deploy Web + API → Run workflow → main** after merging a green PR. The workflow checks the supported branch, runs tests and the bilingual release gate, builds a commit-tagged API image, waits for API readiness and publishes the frontend. Record the commit, image and ready revision.

Verify `/health`, `/ready`, public simulation, protected API rejection, an authorised advice request, report download and frontend CORS. `/health` checks liveness; `/ready` checks MongoDB connectivity. Neither proves that a model provider can answer.

### Configuration

Existing resources: `gcc-coldchain-api`, `gcc-coldchain-ui` and registry `gccchainf8b574e4` in `gcc-coldchain-rg`.

GitHub variables: `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `AZURE_RESOURCE_GROUP`, `AZURE_ACR_NAME`, `AZURE_API_APP_NAME`, `AZURE_STATIC_WEB_APP_NAME`, `PUBLIC_SITE_URL`. The Azure identity trusts the GitHub `production` environment through OIDC, with Contributor access scoped to this resource group. GitHub holds no long-lived Azure client secret.

Container App secrets include `mongodb-uri`, `acr-password`, `api-access-token`, `api-admin-token` and the chosen provider key. Reader and operator tokens must differ and contain at least 32 characters. Set exact HTTPS frontend origins in `API_CORS_ORIGINS`. Keep tokens and client secrets out of frontend builds.

The deployed advice provider is Azure: `ADVISORY_PROVIDER=azure` with `AZURE_OPENAI_API_KEY`. K2 remains selectable, but its configured hostname did not resolve in the published benchmark. Provider selection is explicit. [Auth0 setup](AUTH0.md) covers tenant activation; the current deployment uses legacy tokens.

For a separate environment, start with `infra/web-stack.json`, a private parameter file, and environment-specific identity and secrets. The optional batch job uses the [research guide](../RESEARCH.md#optional-azure-job).

### Domain

`gidha.arshadify.online` uses a `gidha` CNAME pointing at `lively-river-053b63203.3.azurestaticapps.net`. Add the custom hostname to the Static Web App with CNAME validation; Azure provisions HTTPS. Keep unrelated DNS records unchanged.

Allow both HTTPS origins in API CORS. Set `PUBLIC_SITE_URL=https://gidha.arshadify.online` once the hostname is ready; the workflow checks both sites. Include the custom origin and `/auth/callback` in Auth0 settings when activating the tenant.

### Rollback

Update the Container App to the previous recorded ACR `api:<commit-sha>` image. Rebuild and republish the frontend from that same Git revision with the production API URL. Preserve authentication, secret references and CORS settings. Repeat the release checks.

## Security and operating boundaries

| Boundary | Implemented control | Remaining limit |
|---|---|---|
| Access | Explicit Auth0 or legacy mode, endpoint scopes, separate operator access | Auth0 tenant activation pending; no customer isolation |
| Browser | In-memory tokens, exact CORS origins, no client secrets | Shared tokens lack individual attribution |
| Requests | Input validation, body limits, deadlines, per-process quotas | Replicas do not share quotas or job locks |
| Assessments | Server-calculated rules from observations | Expert approval and trusted sensor ingestion needed |
| AI advice | One bounded model request; citation-identifier checks | Recognised references do not establish factual or legal accuracy |
| Reports | Recomputed identifier checks; client-content disclosure | Reports are advisory copies |
| Records | Best-effort MongoDB audit writes | A completed answer may lack a saved audit |
| Research | Content hashes, fixed holdout split, gates reject missing measurements | Paginate wave reads before large-corpus traffic |
| Training | Unsupported execution fails before cloud submission | No training implementation |
| Release | Non-root containers, commit tags, OIDC, readiness gate | Readiness does not check end-to-end model quality |

Keep HTTP pipeline execution disabled in production; use the CLI for batch work. Auth0 verification failures cannot fall back to legacy credentials. Test coverage is described in [evaluation scope](EVALUATION.md).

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

The 30 November model benchmark measured 4.73-second p95 across 36 app requests and 53,156 tokens. It does not establish production latency or cost. Dollar pricing, business impact and the pilot measures above remain unmeasured. [Recorded evidence](../benchmarks/agentic/2026-11-30/FINDINGS.md)

Before a pilot, approve the reference rules, improve answer grounding, connect authenticated readings, complete individual sign-in, establish customer isolation and reliable audit delivery. These are readiness gaps, not completed features.

## Maintenance and recovery

Review dependency alerts, failed checks, provider failures and citation-review outcomes. Test setup in a clean checkout after dependency changes. Restore MongoDB backups into a scratch environment and verify reads before relying on recovery.

Rotate credentials at their issuer, update the secret reference and restart the affected revision. Keep current access and CORS controls during recovery.

MongoDB stores advice traces and batch records. `live_logs` has a 30-day TTL; the operator must approve retention for other collections. Use `scripts/export_wave.py` for individual research waves and keep exports outside git. Agree handling, deletion and backup policies with the pilot customer before collecting their data.
