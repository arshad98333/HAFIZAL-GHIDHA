# Security and reliability boundaries

## Implemented controls

| Boundary | Control |
|---|---|
| Protected API calls | Explicit Auth0 or legacy mode; endpoint scopes; separate operator access |
| Browser access | In-memory tokens, exact CORS origins, no client secrets in the bundle |
| Untrusted requests | Validated inputs, body limits, request deadlines and per-process quotas |
| Shipment assessments | Server-calculated rules from observations; client decisions carry no authority |
| Model answers | Bounded output, provider deadlines and citation-identifier checks |
| Reports | Recomputed identifier checks and disclosure of client-supplied content |
| Research datasets | Content hashes, fixed holdout split and gates that reject missing measurements |
| Training | Unsupported execution fails before cloud submission |
| Deployment | Non-root containers, commit-tagged images, OIDC and readiness checks |

Ask and scenario narration each use one model request. Citation matching checks identifiers, not factual or legal validity. Auth0 failures cannot fall back to legacy credentials. See [the access matrix](AUTH0.md).

## Operational limits

Rate limits and development jobs are process-local. Production keeps HTTP pipeline execution disabled; batch work uses the CLI. Advisory audit writes are best effort. Database reads of research waves need pagination before large-corpus traffic.

Before a customer pilot, validate the rules with qualified experts, approve data retention and handling, test backup restoration, and add shared quotas and customer isolation. Individual identity requires completed Auth0 tenant setup. Authenticated sensor ingestion and GPU training remain unimplemented.

## Verification

Tests cover forged dispositions, missing permissions, malformed tokens, request limits, stream failures, citation claims, dataset leakage and unsupported training. CI checks Python 3.11/3.12, browser journeys, the policy release gate, dependencies and container builds. See [evaluation scope](EVALUATION.md) and [current CI](https://github.com/arshad98333/HAFIZAL-GHIDHA/actions).
