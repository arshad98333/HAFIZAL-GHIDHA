"""JWT and permission boundaries with real RSA signatures and a local JWKS fixture."""

import json
import time

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from cold_chain.api.app import create_app

ISSUER = "https://tenant.example.auth0.com/"
AUDIENCE = "https://coldchain.example/api"


@pytest.fixture
def auth(monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "auth0")
    monkeypatch.setenv("AUTH0_DOMAIN", "tenant.example.auth0.com")
    monkeypatch.setenv("AUTH0_AUDIENCE", AUDIENCE)
    monkeypatch.setenv("AUTH0_SPA_CLIENT_ID", "public-spa-id")
    monkeypatch.setenv("API_ACCESS_TOKEN", "reader-" + "a" * 32)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
    jwk.update(kid="test-key", use="sig", alg="RS256")
    app = create_app()
    calls = []

    def fetch(request):
        calls.append(request)
        assert str(request.url) == ISSUER + ".well-known/jwks.json"
        return httpx.Response(200, json={"keys": [jwk]})

    app.state.auth0_verifier.http = httpx.AsyncClient(transport=httpx.MockTransport(fetch))

    def token(**overrides):
        claims = dict(
            iss=ISSUER,
            aud=AUDIENCE,
            sub="auth0|qa",
            iat=int(time.time()),
            exp=int(time.time()) + 300,
            scope="ask:compliance workspace:qa",
        )
        claims.update(overrides)
        return jwt.encode(claims, key, algorithm="RS256", headers={"kid": "test-key"})

    with TestClient(app) as client:
        yield client, token, calls, key


def bearer(token):
    return {"Authorization": "Bearer " + token}


def test_auth0_configuration_exposes_only_public_fields(auth):
    client, _, _, _ = auth
    data = client.get("/auth/config").json()
    assert data == {
        "mode": "auth0",
        "domain": "tenant.example.auth0.com",
        "audience": AUDIENCE,
        "client_id": "public-spa-id",
        "public_demo": False,
    }


def test_user_identity_and_workspace_come_from_verified_token(auth):
    client, token, calls, _ = auth
    response = client.get("/auth/me", headers=bearer(token()))
    assert response.status_code == 200
    assert response.json()["workspaces"] == ["qa"]
    assert response.json()["actor_type"] == "user"
    assert "email" not in response.json()
    assert client.get("/auth/me", headers=bearer(token())).status_code == 200
    assert len(calls) == 1


def test_m2m_scope_authorizes_report_without_human_role(auth):
    client, token, _, _ = auth
    credential = token(sub="agent@clients", gty="client-credentials", scope="export:reports")
    assert client.get("/auth/me", headers=bearer(credential)).json()["actor_type"] == "agent"
    result = client.post(
        "/export/decision-trace.pdf",
        headers=bearer(credential),
        json={"kind": "ask", "title": "Agent report", "steps": [], "final_answer": "Qualified review required."},
    )
    assert result.status_code == 200
    assert result.content.startswith(b"%PDF")
    assert client.post("/compliance/ask", headers=bearer(credential), json={}).status_code == 403


@pytest.mark.parametrize(
    "changes",
    [
        {"exp": 1},
        {"aud": "public-spa-id"},
        {"iss": "https://attacker.example/"},
        {"sub": ""},
        {"iat": int(time.time()) + 3600},
        {"scope": ["ask:compliance"]},
        {"permissions": "ask:compliance"},
    ],
)
def test_invalid_claims_fail_closed(auth, changes):
    client, token, _, _ = auth
    assert client.get("/auth/me", headers=bearer(token(**changes))).status_code == 401


def test_signature_tampering_and_legacy_secret_are_rejected(auth):
    client, token, _, _ = auth
    raw = token()
    bad = raw.rsplit(".", 1)[0] + ".AAAA"
    for credential in [bad, "reader-" + "a" * 32, "not.a.jwt"]:
        assert client.get("/auth/me", headers=bearer(credential)).status_code == 401


def test_unsigned_and_symmetric_tokens_are_rejected_before_key_fetch(auth):
    client, _, calls, _ = auth
    for alg, secret in [("none", None), ("HS256", "a" * 32)]:
        raw = jwt.encode({"sub": "attacker"}, secret, algorithm=alg, headers={"kid": "test-key"})
        assert client.get("/auth/me", headers=bearer(raw)).status_code == 401
    assert not calls


def test_training_cannot_call_paid_or_operator_routes(auth):
    client, token, _, _ = auth
    headers = bearer(token(scope="workspace:training"))
    assert client.post("/simulate", json={}).status_code == 200
    for path in ["/compliance/ask", "/liveops/narrate", "/export/decision-trace.pdf", "/waves/1/generate"]:
        assert client.post(path, headers=headers, json={}).status_code == 403
    assert client.get("/ledger", headers=headers).status_code == 403


def test_requested_scopes_cannot_override_rbac_permissions(auth):
    client, token, _, _ = auth
    headers = bearer(token(scope="ask:compliance workspace:training", permissions=["workspace:training"]))
    assert client.post("/compliance/ask", headers=headers, json={}).status_code == 403


def test_missing_credentials_are_not_accepted(auth):
    client, _, _, _ = auth
    assert client.get("/auth/me").status_code == 401


def test_unknown_kids_do_not_trigger_unbounded_fetches(auth):
    client, _, calls, key = auth
    for kid in ["missing-1", "missing-2", "missing-3"]:
        raw = jwt.encode({"sub": "attacker"}, key, algorithm="RS256", headers={"kid": kid})
        assert client.get("/auth/me", headers=bearer(raw)).status_code == 401
    assert len(calls) == 1


def test_auth0_outage_returns_unavailable_not_authenticated(auth):
    client, token, _, _ = auth
    verifier = client.app.state.auth0_verifier
    verifier.http = httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(503)))
    response = client.get("/auth/me", headers=bearer(token()))
    assert response.status_code == 503
    assert "token" not in response.text.lower()


def test_rotated_key_is_fetched_after_bounded_refresh(auth, monkeypatch):
    client, token, calls, _ = auth
    monkeypatch.setattr("cold_chain.api.auth0.monotonic", lambda: 100.0)
    assert client.get("/auth/me", headers=bearer(token())).status_code == 200
    rotated = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(rotated.public_key()))
    jwk.update(kid="rotated", use="sig", alg="RS256")
    calls.clear()

    def fetch(request):
        calls.append(request)
        return httpx.Response(200, json={"keys": [jwk]})

    client.app.state.auth0_verifier.http = httpx.AsyncClient(transport=httpx.MockTransport(fetch))
    claims = jwt.decode(token(), options={"verify_signature": False})
    credential = jwt.encode(claims, rotated, algorithm="RS256", headers={"kid": "rotated"})
    assert client.get("/auth/me", headers=bearer(credential)).status_code == 401
    assert not calls
    monkeypatch.setattr("cold_chain.api.auth0.monotonic", lambda: 111.0)
    assert client.get("/auth/me", headers=bearer(credential)).status_code == 200
    assert len(calls) == 1
    assert client.get("/auth/me", headers=bearer(token())).status_code == 401


def test_expired_key_cache_fails_closed_during_outage(auth, monkeypatch):
    client, token, _, _ = auth
    monkeypatch.setattr("cold_chain.api.auth0.monotonic", lambda: 100.0)
    assert client.get("/auth/me", headers=bearer(token())).status_code == 200
    verifier = client.app.state.auth0_verifier
    verifier.http = httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(503)))
    monkeypatch.setattr("cold_chain.api.auth0.monotonic", lambda: 401.0)
    assert client.get("/auth/me", headers=bearer(token())).status_code == 503


def test_jwt_wildcard_does_not_grant_operator_or_advisory_access(auth):
    client, token, _, _ = auth
    headers = bearer(token(scope="*", permissions=["*"]))
    assert client.get("/ledger", headers=headers).status_code == 403
    assert client.post("/compliance/ask", headers=headers, json={}).status_code == 403


@pytest.mark.parametrize("workspace", ["qa", "transport", "business", "training"])
def test_workspace_is_a_verified_permission_not_user_metadata(auth, workspace):
    client, token, _, _ = auth
    identity = client.get(
        "/auth/me",
        headers=bearer(
            token(
                scope=f"workspace:{workspace}",
                permissions=[f"workspace:{workspace}"],
                user_metadata={"roles": ["admin"]},
            )
        ),
    ).json()
    assert identity["workspaces"] == [workspace]
    assert identity["permissions"] == [f"workspace:{workspace}"]


def test_advisory_audit_uses_verified_identity(auth):
    from cold_chain.api.deps import advisory_dep, logbook_dep
    from evals.server import AuditSink, ScriptedProvider

    client, token, _, _ = auth
    book = AuditSink()
    client.app.dependency_overrides[advisory_dep] = lambda: ScriptedProvider()
    client.app.dependency_overrides[logbook_dep] = lambda: book
    response = client.post(
        "/compliance/ask",
        headers=bearer(token(sub="verified@clients", gty="client-credentials")),
        json={"question": "Fish commercial pressure", "actor": {"subject": "forged-admin"}},
    )
    assert response.status_code == 200
    assert "event: done" in response.text
    assert book.records[0]["actor"] == {"subject": "verified@clients", "type": "agent"}


def test_openapi_marks_protected_routes_and_leaves_simulation_public(auth):
    client, _, _, _ = auth
    schema = client.get("/openapi.json").json()
    for path in ["/auth/me", "/compliance/ask", "/liveops/narrate", "/export/decision-trace.pdf"]:
        operation = schema["paths"][path].get("post", schema["paths"][path].get("get"))
        assert operation["security"] == [{"AccessToken": []}]
    assert "security" not in schema["paths"]["/simulate"]["post"]
