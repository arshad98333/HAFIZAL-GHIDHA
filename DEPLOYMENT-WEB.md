# Web deployment

The supported release path is **Actions → Deploy Web + API → Run workflow → main**. Only a main-branch commit can deploy. Tests and the bilingual retrieval gate must pass first. API images use the commit SHA, so a release can be identified and rolled back.

## One-time configuration

The existing resources are `gcc-coldchain-api`, `gcc-coldchain-ui` and registry `gccchainf8b574e4` in `gcc-coldchain-rg`.

GitHub repository variables: `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `AZURE_RESOURCE_GROUP`, `AZURE_ACR_NAME`, `AZURE_API_APP_NAME`, `AZURE_STATIC_WEB_APP_NAME`. The Azure identity trusts the GitHub `production` environment through OIDC and has Contributor access scoped to this resource group. No long-lived Azure client secret is stored in GitHub.

Container App secrets: `mongodb-uri`, `acr-password`, `api-access-token`, `api-admin-token`, and the selected model's API key. Reader and operator credentials must be different and at least 32 characters. `API_CORS_ORIGINS` must contain the exact HTTPS frontend origin. Never embed either API token in the frontend bundle.

Set `ADVISORY_PROVIDER=azure` and `AZURE_OPENAI_API_KEY` for the existing Azure advisory deployment. K2 remains selectable, but its configured hostname was NXDOMAIN during this repair. Switching providers is explicit; there is no silent fallback.

## Release sequence

1. Merge a green PR to `main`.
2. Run the web deployment workflow. It builds the frontend from `package-lock.json`, then builds the API image in ACR.
3. The API update preserves existing secret references and runtime configuration. Readiness must succeed before the UI is uploaded.
4. Verify `/health`, `/ready`, simulation, a protected advisory answer, CORS and the live UI.

Use `infra/web-stack.json` as the starting template for a separate environment. Supply secrets through a private parameter file; configure OIDC and Auth0 for that environment before exposing protected features.

## Rollback

Use the previous recorded ACR `api:<commit-sha>` image to update the Container App. Rebuild the frontend from the same previous Git revision with the production API URL and republish it. A rollback must preserve the current authentication and CORS settings. Never roll back to an unauthenticated application merely to restore a model response.

## Evaluation records

Historical AI results remain tied to their measured source revision. The invalid first diagnostic run is marked separately from the corrected benchmark. See `docs/AGENTIC_EVALUATION.md` for the current benchmark protocol.


## Custom domain

Point the `gidha` CNAME at `lively-river-053b63203.3.azurestaticapps.net`, then add `gidha.arshadify.online` to the Static Web App with CNAME validation. Azure provisions its HTTPS certificate. Keep unrelated DNS records unchanged.

Add `https://gidha.arshadify.online` to the API's `API_CORS_ORIGINS` alongside the Azure hostname. Set GitHub variable `PUBLIC_SITE_URL` to the custom HTTPS URL after Azure reports the hostname ready; the deployment workflow checks both hosts. Include the new origin and `/auth/callback` in Auth0's allowed origins and callbacks when activating the tenant.
