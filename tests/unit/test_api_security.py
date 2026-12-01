"""Access-control tests run without external services or model calls."""

import pytest
from fastapi.testclient import TestClient

from cold_chain.api.app import create_app


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("API_ACCESS_TOKEN", "reader-" + "a" * 32)
    monkeypatch.setenv("API_ADMIN_TOKEN", "operator-" + "b" * 32)
    monkeypatch.setenv("API_CORS_ORIGINS", '["https://compliance.example"]')
    return TestClient(create_app(), raise_server_exceptions=False)


@pytest.mark.parametrize("path", ["/ledger", "/coverage", "/waves/1/plan", "/jobs"])
def test_private_reads_require_operator(client, path):
    assert client.get(path).status_code == 401
    assert client.get(path, headers={"Authorization": "Bearer reader-" + "a" * 32}).status_code == 403


def test_paid_chat_rejects_anonymous_requests_before_dependencies(client):
    response = client.post("/compliance/ask", json={"question": "Can this food ship?"})
    assert response.status_code == 401


def test_pipeline_disabled_even_for_authenticated_operator(client):
    response = client.post("/waves/1/generate", headers={"Authorization": "Bearer operator-" + "b" * 32})
    assert response.status_code == 503


def test_cors_only_allows_configured_origin(client):
    response = client.options(
        "/simulate", headers={"Origin": "https://attacker.example", "Access-Control-Request-Method": "POST"}
    )
    assert "access-control-allow-origin" not in response.headers
    allowed = client.options(
        "/simulate", headers={"Origin": "https://compliance.example", "Access-Control-Request-Method": "POST"}
    )
    assert allowed.headers["access-control-allow-origin"] == "https://compliance.example"


def test_public_simulation_remains_available_and_has_security_headers(client):
    response = client.post("/simulate", json={})
    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"


def test_body_limit_rejects_oversized_payload(client):
    response = client.post("/simulate", content=b"x" * 300_000, headers={"Content-Type": "application/json"})
    assert response.status_code == 413


@pytest.mark.parametrize("payload", [{"product": "unknown"}, {"jurisdiction": "XX"}, {"fault_mode": "invented"}])
def test_public_simulation_validates_categories(client, payload):
    assert client.post("/simulate", json=payload).status_code == 422


def test_paid_budget_rejects_before_model_dependencies(client):
    client.app.state.api_settings.requests_per_minute = 1
    headers = {"Authorization": "Bearer reader-" + "a" * 32}
    # Invalid reports must not consume admission budget.
    assert client.post("/export/decision-trace.pdf", headers=headers, json={}).status_code == 422
    assert len(client.app.state.paid_requests["legacy-reader"]) == 0
    valid = {"kind": "ask", "title": "Review", "steps": [], "final_answer": "Ask a QA officer."}
    assert client.post("/export/decision-trace.pdf", headers=headers, json=valid).status_code == 200
    response = client.post("/compliance/ask", headers=headers, json={"question": "Can this food ship?"})
    assert response.status_code == 429
    assert response.headers["Retry-After"] == "60"


def test_authenticated_advisory_report_renders_pdf(client):
    response = client.post(
        "/export/decision-trace.pdf",
        headers={"Authorization": "Bearer reader-" + "a" * 32},
        json={
            "kind": "ask",
            "title": "Chilled fish review",
            "jurisdiction": "AE",
            "product": "finfish_seafood",
            "steps": [],
            "final_answer": "Confirm the temperature log with a qualified QA officer.",
            "citation_eval": {"all_verified": True},
        },
    )
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF-")
