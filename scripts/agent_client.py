"""Authenticate an external agent to the API without exposing its client secret."""

import argparse
import json
import os
import re
from urllib.parse import urlsplit

import httpx
from dotenv import dotenv_values


def machine_token(domain, client_id, secret, audience, scope):
    response = httpx.post(
        f"https://{domain}/oauth/token",
        timeout=20,
        json={
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": secret,
            "audience": audience,
            "scope": scope,
        },
    )
    if response.is_error:
        raise RuntimeError(
            f"Auth0 rejected the machine token request (HTTP {response.status_code}). Check the API client grant."
        )
    token = response.json().get("access_token")
    if not isinstance(token, str) or not token:
        raise RuntimeError("Auth0 did not return an access token.")
    return token


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("command", choices=["whoami", "ask", "simulate"])
    parser.add_argument("question", nargs="?")
    args = parser.parse_args()
    values = {**dotenv_values(args.env_file), **os.environ}
    domain = values.get("AUTH0_DOMAIN") or values.get("domain", "")
    audience = values.get("AUTH0_AUDIENCE", "")
    api_url = values.get("AGENT_API_URL") or audience
    client_id = values.get("AUTH0_CLIENT_ID") or values.get("client_id")
    secret = values.get("AUTH0_CLIENT_SECRET") or values.get("client_secret")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]+\.[A-Za-z]{2,}", domain):
        parser.error("AUTH0_DOMAIN must be a tenant hostname.")
    if not all([audience, api_url, client_id, secret]):
        parser.error("Set AUTH0_AUDIENCE, AUTH0_CLIENT_ID, AUTH0_CLIENT_SECRET and optionally AGENT_API_URL.")
    url = urlsplit(api_url)
    if (
        (url.scheme != "https" and not (url.scheme == "http" and url.hostname in {"localhost", "127.0.0.1"}))
        or url.username
        or url.query
        or url.fragment
    ):
        parser.error("AGENT_API_URL requires HTTPS, except for local development.")
    if args.command == "ask" and not args.question:
        parser.error("ask requires a question.")
    scope = "ask:compliance" if args.command == "ask" else ""
    token = machine_token(domain, client_id, secret, audience, scope)
    with httpx.Client(
        base_url=api_url.rstrip("/"), headers={"Authorization": f"Bearer {token}"}, timeout=180, follow_redirects=False
    ) as client:
        if args.command == "ask":
            final = None
            done = False
            event = ""
            with client.stream("POST", "/compliance/ask", json={"question": args.question}) as response:
                if response.is_error:
                    raise RuntimeError(f"API rejected the request (HTTP {response.status_code}).")
                for line in response.iter_lines():
                    if line.startswith("event: "):
                        event = line[7:]
                    elif line.startswith("data: "):
                        if event == "final":
                            final = json.loads(line[6:])
                        elif event == "done":
                            done = True
            if not done or not final or final.get("status") == "failed":
                raise RuntimeError("The advisory did not complete successfully; inspect service availability.")
            print(json.dumps(final, ensure_ascii=False, indent=2))
        else:
            response = client.get("/auth/me") if args.command == "whoami" else client.post("/simulate", json={})
            if response.is_error:
                raise RuntimeError(f"API rejected the request (HTTP {response.status_code}).")
            print(json.dumps(response.json(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, httpx.HTTPError) as exc:
        raise SystemExit(str(exc)) from None
