"""Plan or provision this project's Auth0 API, SPA, roles and client grants."""

from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path

import httpx
from dotenv import dotenv_values

PROJECT = "HAFIZAL-GHIDHA"
API_URL = "https://gcc-coldchain-api.grayfield-8c57c3df.uaenorth.azurecontainerapps.io"
UI_URL = "https://gidha.arshadify.online"
AZURE_UI_URL = "https://lively-river-053b63203.3.azurestaticapps.net"
MACHINE_SCOPES = ["ask:compliance", "explain:scenarios", "export:reports"]
ROLES = {
    "QA officers": ["workspace:qa", "approve:cases", *MACHINE_SCOPES],
    "Senior QA": ["workspace:qa", "approve:cases", "signoff:cases", *MACHINE_SCOPES],
    "Transport supervisors": ["workspace:transport", *MACHINE_SCOPES],
    "Food businesses": ["workspace:business", "ask:compliance", "export:reports"],
    "Training teams": ["workspace:training"],
}
SCOPES = {
    "approve:cases": "Approve, return or override advisory cases (named human only)",
    "signoff:cases": "Provide an independent senior QA sign-off (named human only)",
    "ask:compliance": "Request advisory compliance answers",
    "explain:scenarios": "Request explanations of synthetic shipment scenarios",
    "export:reports": "Export client-supplied advisory PDFs",
    "workspace:qa": "Use the QA officer workspace",
    "workspace:transport": "Use the refrigerated transport workspace",
    "workspace:business": "Use the food-business workspace",
    "workspace:training": "Use the training workspace",
    "read:operations": "Read internal pipeline operations (operators only)",
    "run:pipeline": "Submit pipeline work (disabled in production)",
}
USER_SCOPES = [scope for scope in SCOPES if scope not in {"read:operations", "run:pipeline"}]


class Management:
    def __init__(self, domain, token):
        self.http = httpx.Client(
            base_url=f"https://{domain}/api/v2/",
            headers={"Authorization": f"Bearer {token}"},
            timeout=20,
            follow_redirects=False,
        )

    def call(self, method, path, **kwargs):
        response = self.http.request(method, path, **kwargs)
        if response.is_error:
            raise RuntimeError(
                f"Auth0 {method} {path} returned HTTP {response.status_code}. Check the management grant."
            )
        return response.json() if response.content else None

    def items(self, path, **filters):
        rows = []
        for page in range(100):
            batch = self.call("GET", path, params={"per_page": 100, "page": page, **filters})
            if not isinstance(batch, list):
                raise RuntimeError(f"Unexpected list response from {path}")
            rows.extend(batch)
            if len(batch) < 100:
                return rows
        raise RuntimeError(f"Pagination limit reached for {path}")


def provision(api: Management, domain, audience, origins, connection):
    resources = [r for r in api.items("resource-servers") if r["identifier"] == audience]
    resource = resources[0] if resources else None
    if resource and resource["name"] != PROJECT:
        raise RuntimeError(
            "The audience already belongs to a differently named API; choose the project audience explicitly."
        )
    spec = {
        "name": PROJECT,
        "signing_alg": "RS256",
        "token_lifetime": 3600,
        "token_lifetime_for_web": 3600,
        "enforce_policies": True,
        "token_dialect": "access_token_authz",
        "allow_offline_access": False,
        "subject_type_authorization": {
            "user": {"policy": "require_client_grant"},
            "client": {"policy": "require_client_grant"},
        },
        "scopes": [{"value": value, "description": description} for value, description in SCOPES.items()],
    }
    if resource:
        unknown = [s for s in resource.get("scopes", []) if s["value"] not in SCOPES]
        spec["scopes"].extend(unknown)
        api.call("PATCH", f"resource-servers/{resource['id']}", json=spec)
    else:
        resource = api.call("POST", "resource-servers", json={**spec, "identifier": audience})

    clients = api.items("clients", fields="client_id,name,app_type,client_metadata,grant_types", include_fields="true")
    spas = [c for c in clients if c.get("client_metadata", {}).get("project") == PROJECT and c["app_type"] == "spa"]
    if len(spas) > 1:
        raise RuntimeError("More than one project SPA exists. Resolve the duplicate before provisioning.")
    spa_spec = {
        "name": PROJECT + " Web",
        "app_type": "spa",
        "oidc_conformant": True,
        "token_endpoint_auth_method": "none",
        "grant_types": ["authorization_code"],
        "callbacks": [origin + "/auth/callback" for origin in origins],
        "allowed_logout_urls": origins,
        "web_origins": origins,
        "allowed_origins": origins,
        "client_metadata": {"project": PROJECT},
    }
    if spas:
        spa = spas[0]
        api.call("PATCH", f"clients/{spa['client_id']}", json=spa_spec)
    else:
        spa = api.call("POST", "clients", json=spa_spec)
    machines = [
        c
        for c in clients
        if c.get("client_metadata", {}).get("project") == PROJECT and c["app_type"] == "non_interactive"
    ]
    if len(machines) > 1:
        raise RuntimeError("More than one project machine client exists. Resolve the duplicate before provisioning.")
    if machines:
        machine = api.call("GET", f"clients/{machines[0]['client_id']}")
    else:
        machine = api.call(
            "POST",
            "clients",
            json={
                "name": PROJECT + " Agent",
                "app_type": "non_interactive",
                "grant_types": ["client_credentials"],
                "token_endpoint_auth_method": "client_secret_post",
                "client_metadata": {"project": PROJECT},
            },
        )
    machine_id = machine["client_id"]
    if not machine.get("client_secret"):
        raise RuntimeError("The management grant needs read:client_keys to read the existing agent credential.")

    grants = api.items("client-grants", audience=audience)
    for client_id, subject_type, scopes in [
        (machine_id, "client", MACHINE_SCOPES),
        (spa["client_id"], "user", USER_SCOPES),
    ]:
        current = next(
            (g for g in grants if g["client_id"] == client_id and g.get("subject_type", "client") == subject_type), None
        )
        if current:
            api.call("PATCH", f"client-grants/{current['id']}", json={"scope": scopes, "allow_all_scopes": False})
        else:
            api.call(
                "POST",
                "client-grants",
                json={
                    "client_id": client_id,
                    "audience": audience,
                    "scope": scopes,
                    "subject_type": subject_type,
                    "allow_all_scopes": False,
                },
            )

    existing_roles = api.items("roles")
    role_ids = {}
    for title, permissions in ROLES.items():
        name = PROJECT + " / " + title
        role = next((r for r in existing_roles if r["name"] == name), None)
        if not role:
            role = api.call("POST", "roles", json={"name": name, "description": "Project workspace: " + title})
        api.call(
            "POST",
            f"roles/{role['id']}/permissions",
            json={
                "permissions": [
                    {"resource_server_identifier": audience, "permission_name": scope} for scope in permissions
                ]
            },
        )
        role_ids[title] = role["id"]

    connections = api.items("connections", name=connection, fields="id,name,enabled_clients", include_fields="true")
    selected = next((c for c in connections if c["name"] == connection), None)
    if not selected:
        raise RuntimeError("The selected login connection does not exist; rerun with --connection matching the tenant.")
    enabled = selected.get("enabled_clients", [])
    if spa["client_id"] not in enabled:
        api.call("PATCH", f"connections/{selected['id']}", json={"enabled_clients": [*enabled, spa["client_id"]]})
    return {
        "AUTH_MODE": "auth0",
        "AUTH0_DOMAIN": domain,
        "AUTH0_AUDIENCE": audience,
        "AUTH0_SPA_CLIENT_ID": spa["client_id"],
        "machine_client_id": machine_id,
        "roles": role_ids,
    }, machine["client_secret"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--audience")
    parser.add_argument("--origin", action="append", help="Allowed web origin; repeat for localhost")
    parser.add_argument("--connection", default="Username-Password-Authentication")
    parser.add_argument("--output", default="out/auth0-config.json")
    parser.add_argument(
        "--agent-env", default="out/auth0-agent.env", help="Private generated agent credentials; never commit"
    )
    parser.add_argument("--apply", action="store_true", help="Create/update project resources; default prints a plan")
    args = parser.parse_args()
    values = {**dotenv_values(args.env_file), **os.environ}
    domain = values.get("AUTH0_DOMAIN") or values.get("domain", "")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]+\.[A-Za-z]{2,}", domain):
        parser.error("Set AUTH0_DOMAIN to the Auth0 tenant hostname, without https:// or a path.")
    audience = args.audience or values.get("AUTH0_AUDIENCE") or API_URL
    origins = args.origin or [UI_URL, AZURE_UI_URL, "http://localhost:5173", "http://127.0.0.1:5173"]
    client_id = values.get("AUTH0_CLIENT_ID") or values.get("client_id")
    secret = values.get("AUTH0_CLIENT_SECRET") or values.get("client_secret")
    if not args.apply:
        print(
            json.dumps(
                {
                    "tenant": domain,
                    "audience": audience,
                    "origins": origins,
                    "roles": ROLES,
                    "machine_scopes": MACHINE_SCOPES,
                    "assigns_users": False,
                },
                indent=2,
            )
        )
        return
    token = values.get("AUTH0_MANAGEMENT_TOKEN")
    if not token:
        if not client_id or not secret:
            parser.error("Set both AUTH0_CLIENT_ID and AUTH0_CLIENT_SECRET, or AUTH0_MANAGEMENT_TOKEN.")
        response = httpx.post(
            f"https://{domain}/oauth/token",
            timeout=20,
            json={
                "client_id": client_id,
                "client_secret": secret,
                "audience": f"https://{domain}/api/v2/",
                "grant_type": "client_credentials",
            },
        )
        if response.is_error:
            parser.error(
                f"Management token exchange returned HTTP {response.status_code}; the client needs a management grant."
            )
        token = response.json()["access_token"]
    api = Management(domain, token)
    try:
        result, agent_secret = provision(api, domain, audience, origins, args.connection)
    finally:
        api.http.close()
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    agent_env = Path(args.agent_env)
    agent_env.parent.mkdir(parents=True, exist_ok=True)
    from dotenv import set_key

    for key, value in {
        "AUTH0_DOMAIN": domain,
        "AUTH0_AUDIENCE": audience,
        "AGENT_API_URL": audience,
        "AUTH0_CLIENT_ID": result["machine_client_id"],
        "AUTH0_CLIENT_SECRET": agent_secret,
    }.items():
        set_key(agent_env, key, value)
    print(f"Private agent credentials saved to {agent_env}; this client has no Management API grant.")
    print(f"Project configuration saved to {output}. No secrets are included. Assign human roles through Auth0.")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, httpx.HTTPError) as exc:
        raise SystemExit(str(exc)) from None
