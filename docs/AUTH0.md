# Human and agent identity

## Public demonstration

The deployed demo starts access automatically. `PUBLIC_DEMO_ENABLED=true` enables
`POST /auth/demo-session` in legacy mode. The server issues one-hour, HS256-signed
visitor credentials using a purpose-specific key derived from `API_ACCESS_TOKEN`.
The shared credential stays on the server. The browser keeps its visitor token in
memory and renews it on use near expiry; refreshing or an hour without use starts
a new visit. Demo cases belong to that visit and cannot be read by other visitors.

Demo permissions cover questions, scenario explanations, draft cases and advisory
PDFs. Demo users cannot confirm evidence, approve, override, sign off, read the
review queue or access internal operations. MongoDB enforces the following fixed-window limits across replicas:

| Limit | Allowance |
|---|---|
| Session issuance, including renewal | 10 per minute and 60 per UTC day per network |
| Paid actions, including PDF export and case resume | 5 per minute per network |
| Model reservations per visitor | 100,000 tokens per UTC day |
| Model reservations per network | The lower of 200,000 tokens or 20% of the total demo allowance per UTC day |
| Total demo reservations | `API_DAILY_TOKEN_BUDGET`, default 1,000,000 tokens per UTC day |

An advice request reserves 100,000 tokens; a case reserves 25,000. Reservations
are conservative ceilings, not billed usage. Individual limits run before the
global reservation. Rejected or failed work may retain earlier reservations;
no model call happens without passing every applicable limit. HTTP 429 includes
`Retry-After`. Storage failure denies new demo work rather than skipping limits.

A network means one IPv4 address or one IPv6 /64. New sessions cannot reset its
allowance. Signed visitor tokens are bound to that network; a network change
requires a new visit. Shared office networks share this allowance. Limits reduce
single-network abuse; a distributed attacker can still exhaust the total demo
allowance. Named Auth0 accounts are the next step for a customer deployment.

`DEMO_TRUST_AZURE_INGRESS=true` is set by the Azure deployment. It trusts only the
rightmost `X-Forwarded-For` address, which [Container Apps appends](https://learn.microsoft.com/azure/container-apps/ingress#http-headers).
Do not enable this setting on a directly exposed server or behind a different
proxy chain. Local servers use the socket peer and ignore forwarded headers.
Network addresses are HMAC-hashed before use and are not stored or logged raw.
Quota records expire after two days. Public demo access does not establish a
named identity or customer isolation. Use synthetic data only.

The deployment workflow reads the GitHub variable `PUBLIC_DEMO_ENABLED`, which
defaults to `false`. Set it to `false` and redeploy to disable both issuance and
existing visitor tokens. Switching to Auth0 mode also disables demo access.
Direct legacy API clients can still supply their private tokens; the website has
no manual token form. No frontend environment variable may contain those secrets.

## Named people and agents

The browser and agents use separate Auth0 applications. FastAPI accepts API access
tokens signed with RS256 by the configured tenant; it checks the issuer, audience,
expiry, issued-at time, subject and endpoint permission. ID tokens are not API
credentials. The API never needs a client secret or a Management API token.

## Permission matrix

| Identity | Workspace | Ask | Explain scenario | Export PDF | Internal operations |
|---|---|---|---|---|---|
| QA officers | `qa` | Yes | Yes | Yes | No |
| Transport supervisors | `transport` | Yes | Yes | Yes | No |
| Food businesses | `business` | Yes | No | Yes | No |
| Training teams | `training` | No | No | No | No |
| Dedicated agent | None | Yes | Yes | Yes | No |

Simulation, synthetic scenarios and the architecture page are public. Training
teams practise with these deterministic scenarios; they cannot incur model costs.
Human roles are assigned by an Auth0 administrator. Selecting a workspace never
grants a role. A newly registered user with no assigned role has no paid access.

The API permissions are `ask:compliance`, `explain:scenarios`, `export:reports`,
four `workspace:*` permissions, `read:operations` and `run:pipeline`. No provided
persona or agent is granted the last two. HTTP pipeline execution also remains
disabled in production, independently of token scopes.

## Provision the tenant

Use a tenant administrator's setup client or a temporary Management API token.
Provisioning needs `read/create/update:resource_servers`, `read/create/update:clients`,
`read:client_keys`, `read/create/update:client_grants`, `read/create/update:roles`,
and `read/update:connections` (the slash notation means each corresponding scope).
Grant these only to the setup client. Keep these credentials in an ignored `.env`:

```dotenv
AUTH0_DOMAIN=your-tenant.us.auth0.com
AUTH0_CLIENT_ID=<setup application ID>
AUTH0_CLIENT_SECRET=<setup application secret>
# Alternatively: AUTH0_MANAGEMENT_TOKEN=<temporary token>
```

Lowercase `domain`, `client_id` and `client_secret` are accepted for the existing
local setup. Process environment values take precedence over the selected file.

```sh
python scripts/configure_auth0.py --env-file .env
python scripts/configure_auth0.py --env-file .env --apply
```

The first command prints a plan. Applying creates or updates only project-named
resources: an RBAC API, a public SPA, a dedicated confidential agent, grants,
four roles and the selected database connection's allowed client list. It keeps
other applications on that connection. Use `--connection` for a different existing
connection. Use repeated `--origin` flags to set the complete callback/origin
allowlist; defaults include `https://gidha.arshadify.online`, the Azure Static Web
Apps hostname and localhost port 5173.

The API requires client grants for both user and machine access. The SPA uses
authorization code with PKCE, no client secret, memory-only access-token caching
and no refresh-token grant. Browser reload can restore a session through Auth0
where browser cookie policy permits; otherwise the user signs in again. The user
grant caps available scopes; RBAC further limits them to the user's assignments.
The server intersects `scope` with `permissions` when Auth0 supplies both.

Provisioning writes public deployment fields to `out/auth0-config.json` and the
dedicated agent's credentials to **private** `out/auth0-agent.env`. Both are ignored
by Git. The runtime agent has only this application's three advisory scopes and
no Management API grant. Never put its secret in a `VITE_*` variable or share it
with browser users. Remove the setup client's administrative grant after setup
when no longer needed; rotate runtime secrets if exposed.

In Auth0 Dashboard → User Management → Users, assign the appropriate
`HAFIZAL-GHIDHA / …` role to each authorized person. There are no shared passwords,
invented users or automatic privileged role assignments. If public self-signup
is enabled on the selected connection, signup alone does not authorize paid APIs.

## Activate the API

Configure these **public** server variables from the generated configuration:

```dotenv
AUTH_MODE=auth0
AUTH0_DOMAIN=your-tenant.us.auth0.com
AUTH0_AUDIENCE=https://your-api.example.com
AUTH0_SPA_CLIENT_ID=<public SPA application ID>
```

`GET /auth/config` supplies these public fields to the browser at runtime. The
frontend has no Auth0 build secrets. Allow the exact UI origin in
`API_CORS_ORIGINS` and register `${origin}/auth/callback` in Auth0.

Deploy the new image before activating these variables. The existing deployment
workflow preserves Container Apps environment settings; `infra/web-stack.json`
also accepts the four Auth0 parameters for fresh infrastructure. Verify
`/health`, `/ready` and `/auth/config`, then test a real access token against
`/auth/me`. In `auth0` mode old shared access/operator tokens are rejected, even
if they remain in the server environment. Missing Auth0 settings fail startup.
`legacy` mode exists for local fixtures and an explicit migration rollback; an
Auth0 outage never silently switches to it.

## Run an agent

```sh
python scripts/agent_client.py --env-file out/auth0-agent.env whoami
python scripts/agent_client.py --env-file out/auth0-agent.env simulate
python scripts/agent_client.py --env-file out/auth0-agent.env ask "Can partially thawed goods be refrozen?"
```

The CLI exchanges client credentials at the tenant's `/oauth/token` endpoint with
`grant_type=client_credentials` and this API's audience. For an advisory it requests
only `ask:compliance`, holds the access token in memory, and sends
`Authorization: Bearer <access_token>` to `/compliance/ask`. It consumes the SSE
stream through its final and done events. HTTP and provider failures exit nonzero;
`needs_review` answers remain visibly marked as advisory output. Tokens and secrets
are never printed. Use `AGENT_API_URL` when the audience is an identifier rather
than a routable URL.

Other agent operations are `POST /liveops/narrate` with `explain:scenarios` and
`POST /export/decision-trace.pdf` with `export:reports`. Request bodies are defined
in `/openapi.json`; the PDF contains client-supplied advisory material, not an
independently verified shipment approval. Missing/invalid tokens return 401;
insufficient permissions return 403; unavailable signing keys return 503.

## Verification and limits

`tests/unit/test_auth0.py` signs real RSA JWTs against a local JWKS fixture. It
covers invalid signatures, issuer/audience/expiry, malformed claims, algorithm
confusion, key rotation, fetch throttling, outage behavior, all workspace claims,
permission intersections, audit attribution and rejection of legacy credentials.
Browser tests verify the PKCE request, callback and audience parameters, public
simulation, unavailable-config handling and the portfolio layout on desktop/mobile.
These fixtures do not claim that a real user completed Universal Login.

JWKS keys are cached for five minutes; unknown keys can cause at most one refresh
per ten seconds per process. A newly rotated key can require a retry within that
window. Signed access tokens remain valid until expiry; role revocation does not
instantly revoke an already issued token. Provisioned token lifetime is one hour.
Audit records include the verified subject and actor type, never the bearer token.
Audit delivery is best effort and rate limiting is per process; shared limits,
durable audit delivery and business-level data isolation are future pilot work.

References: [Auth0 React SDK](https://auth0.com/docs/libraries/auth0-react),
[client credentials](https://auth0.com/docs/get-started/authentication-and-authorization-flow/client-credentials-flow),
[API access policies](https://auth0.com/blog/developers-guide-api-access-policies-auth0/),
[RBAC](https://auth0.com/docs/manage-users/access-control/configure-core-rbac/rbac-users).
