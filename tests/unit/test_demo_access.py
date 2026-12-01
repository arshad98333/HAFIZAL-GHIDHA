import time
from unittest.mock import AsyncMock

import jwt
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from cold_chain.api import demo
from cold_chain.api.deps import logbook_dep
from evals.server import ACCESS_TOKEN, create_eval_app


@pytest.fixture
def client():
    with TestClient(create_eval_app(), client=("203.0.113.10", 50000)) as value:
        yield value


def credentials(client):
    response = client.post("/auth/demo-session")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    data = response.json()
    assert ACCESS_TOKEN not in response.text
    assert 3500 < data["expires_at"] - time.time() <= demo.LIFETIME
    return {"Authorization": "Bearer " + data["access_token"]}


def test_automatic_session_has_only_advisory_permissions(client):
    assert client.get("/auth/config").json()["public_demo"] is True
    headers = credentials(client)
    assert client.get("/auth/me", headers=headers).json() == {
        "actor_type": "demo",
        "permissions": sorted(demo.PERMISSIONS),
        "workspaces": [],
    }
    assert client.get("/ledger", headers=headers).status_code == 403
    assert client.get("/review-queue", headers=headers).status_code == 403
    report = client.post(
        "/export/decision-trace.pdf",
        headers=headers,
        json={"kind": "ask", "title": "Demo", "steps": [], "final_answer": "Ask a qualified officer."},
    )
    assert report.status_code == 200 and report.content.startswith(b"%PDF")
    assert client.post("/compliance/ask", json={"question": "Can it ship?"}).status_code == 401
    answer = client.post("/compliance/ask", headers=headers, json={"question": "Fish commercial pressure"})
    assert answer.status_code == 200 and "event: final" in answer.text


def test_demo_cases_are_private_and_cannot_be_approved(client):
    owner, other = credentials(client), credentials(client)
    result = client.post("/cases", headers=owner, json={"product": "chilled_dairy", "jurisdiction": "AE"})
    assert result.status_code == 201
    case = result.json()
    path = "/cases/" + case["id"]
    assert case["final"] is None
    assert client.get(path, headers=owner).status_code == 200
    assert client.get(path, headers=other).status_code == 404
    assert client.get("/cases", headers=other).json() == []
    assert client.get(path + "/events", headers=other).status_code == 404
    assert client.get(path + "/report.pdf", headers=other).status_code == 404
    assert client.get(path + "/report.pdf", headers=owner).status_code == 409
    for action in ("approve", "signoff", "override", "return", "confirm-evidence", "answer"):
        assert client.post(path + "/" + action, headers=owner, json={"version": case["version"]}).status_code == 403
    renewed = client.post("/auth/demo-session", headers=owner)
    assert renewed.status_code == 200
    assert client.get(path, headers={"Authorization": "Bearer " + renewed.json()["access_token"]}).status_code == 200


@pytest.mark.parametrize(
    "change", [{"exp": 1}, {"iat": 1}, {"aud": "other"}, {"iss": "other"}, {"sub": "legacy-operator"}]
)
def test_modified_claims_fail_closed(client, change):
    settings = client.app.state.api_settings
    token = credentials(client)["Authorization"][7:]
    claims = jwt.decode(token, options={"verify_signature": False})
    claims.update(change)
    forged = jwt.encode(claims, demo.signing_key(settings), algorithm="HS256")
    headers = {"Authorization": "Bearer " + forged}
    assert client.get("/auth/me", headers=headers).status_code == 401
    assert client.post("/auth/demo-session", headers=headers).status_code == 401


def test_signature_and_algorithm_confusion_are_rejected(client):
    token = credentials(client)["Authorization"][7:]
    claims = jwt.decode(token, options={"verify_signature": False})
    for forged in (
        jwt.encode(claims, "wrong-signing-key-" * 3, algorithm="HS256"),
        jwt.encode(claims, ACCESS_TOKEN, algorithm="HS256"),
        jwt.encode(claims, "", algorithm="none"),
    ):
        assert client.get("/auth/me", headers={"Authorization": "Bearer " + forged}).status_code == 401
    claims.update(permissions=["*", "approve:cases"], actor_type="user")
    signed = jwt.encode(claims, demo.signing_key(client.app.state.api_settings), algorithm="HS256")
    identity = client.get("/auth/me", headers={"Authorization": "Bearer " + signed}).json()
    assert identity["actor_type"] == "demo" and identity["permissions"] == sorted(demo.PERMISSIONS)


def test_demo_can_be_disabled_without_opening_anonymous_access(client):
    headers = credentials(client)
    client.app.state.api_settings.public_demo_enabled = False
    assert client.get("/auth/config").json()["public_demo"] is False
    assert client.post("/auth/demo-session").status_code == 404
    assert client.get("/auth/me", headers=headers).status_code == 401
    client.app.state.api_settings.public_demo_enabled = True
    client.app.state.api_settings.auth_mode = "auth0"
    assert client.get("/auth/config").json()["public_demo"] is False
    assert client.post("/auth/demo-session").status_code == 404


def test_new_sessions_share_the_minute_limit(client):
    first, second = credentials(client), credentials(client)
    client.app.state.api_settings.requests_per_minute = 1
    body = {"kind": "ask", "title": "Demo", "steps": [], "final_answer": "Review the evidence."}
    assert client.post("/export/decision-trace.pdf", headers=first, json=body).status_code == 200
    assert client.post("/export/decision-trace.pdf", headers=second, json=body).status_code == 429


def test_new_sessions_cannot_bypass_the_shared_daily_budget(client):
    calls = []

    async def reserve(subject, amount, limit):
        calls.append((subject, amount, limit))
        if len(calls) > 1:
            raise HTTPException(429, "Daily model budget reached.")

    book = AsyncMock()
    book.reserve_api_tokens.side_effect = reserve
    client.app.dependency_overrides[logbook_dep] = lambda: book
    body = {"product": "chilled_dairy", "jurisdiction": "AE"}
    assert client.post("/cases", headers=credentials(client), json=body).status_code == 201
    assert client.post("/cases", headers=credentials(client), json=body).status_code == 429
    assert calls == [("public-demo", 25000, 1_000_000)] * 2
    assert sum(len(q) for q in client.app.state.paid_requests.values()) == 1
