from unittest.mock import AsyncMock

from fastapi import Request
from fastapi.testclient import TestClient

from cold_chain.api.app import create_app
from cold_chain.api.auth0 import Principal
from cold_chain.api.deps import advisory_dep, logbook_dep
from cold_chain.api.routes.cases import store_dep
from cold_chain.api.security import authenticate
from evals.case_paths import MemoryCaseStore, ScriptedCaseProvider


def make_client(monkeypatch):
    monkeypatch.setenv("API_ACCESS_TOKEN", "api-test-" + "a" * 32)
    app = create_app()
    store = MemoryCaseStore()
    app.dependency_overrides[store_dep] = lambda: store
    app.dependency_overrides[advisory_dep] = lambda: ScriptedCaseProvider()
    app.dependency_overrides[logbook_dep] = lambda: AsyncMock()

    async def identity(request: Request):
        name = request.headers.get("X-Test-Actor", "officer")
        permissions = {"ask:compliance", "export:reports"}
        if name in {"officer", "senior"}:
            permissions.add("approve:cases")
        if name == "senior":
            permissions.add("signoff:cases")
        principal = Principal("auth0|" + name, "agent" if name == "machine" else "user", frozenset(permissions))
        request.state.principal = principal
        return principal

    app.dependency_overrides[authenticate] = identity
    return TestClient(app), store


def test_case_http_contract_and_independent_signoff(monkeypatch):
    client, _ = make_client(monkeypatch)
    response = client.post(
        "/cases",
        json={
            "product": "frozen_goods",
            "jurisdiction": "AE",
            "readings_c": [-2, -18],
            "interval_min": 15,
            "days_since_production": 2,
        },
    )
    assert response.status_code == 201
    case = response.json()
    assert case["assessment"]["disposition"] == "reject" and case["final"] is None
    assert "lease" not in case
    case_id = case["id"]
    assert client.get(f"/cases/{case_id}/report.pdf").status_code == 409
    assert client.get(f"/cases/{case_id}", headers={"X-Test-Actor": "stranger"}).status_code == 404
    assert client.post(
        f"/cases/{case_id}/approve", json={"version": case["version"]}, headers={"X-Test-Actor": "machine"}
    ).status_code in {403, 404}
    response = client.post(f"/cases/{case_id}/approve", json={"version": case["version"]})
    assert response.status_code == 200
    case = response.json()
    assert case["stage"] == "awaiting_second_signoff"
    assert (
        client.post(f"/cases/{case_id}/signoff", json={"version": case["version"], "reason": "Review"}).status_code
        == 403
    )
    response = client.post(
        f"/cases/{case_id}/signoff",
        json={"version": case["version"], "reason": "Evidence independently reviewed."},
        headers={"X-Test-Actor": "senior"},
    )
    assert response.status_code == 200
    case = response.json()
    assert case["final"]["actor"] == "auth0|senior"
    report = client.get(f"/cases/{case_id}/report.pdf")
    assert report.status_code == 200 and report.content.startswith(b"%PDF")
    assert client.get(f"/cases/{case_id}/report.pdf", headers={"X-Test-Actor": "stranger"}).status_code == 404
    events = client.get(f"/cases/{case_id}/events")
    assert events.status_code == 200 and "event: checkpoint" in events.text and "event: done" in events.text
    cursor = len(case["events"])
    assert (
        "event: checkpoint" not in client.get(f"/cases/{case_id}/events", headers={"Last-Event-ID": str(cursor)}).text
    )


def test_case_request_validation_cannot_supply_outcome(monkeypatch):
    client, _ = make_client(monkeypatch)
    assert (
        client.post(
            "/cases", json={"product": "chilled_dairy", "jurisdiction": "AE", "assessment": {"disposition": "accept"}}
        ).status_code
        == 422
    )


def test_daily_budget_failure_rolls_back_rate_admission(monkeypatch):
    from fastapi import HTTPException

    client, _ = make_client(monkeypatch)
    book = AsyncMock()
    book.reserve_api_tokens.side_effect = HTTPException(429, "Daily model budget reached.")
    client.app.dependency_overrides[logbook_dep] = lambda: book
    response = client.post("/cases", json={"product": "chilled_dairy", "jurisdiction": "AE"})
    assert response.status_code == 429
    assert len(client.app.state.paid_requests["auth0|officer"]) == 0


def test_review_queue_requires_human_permission_and_includes_flagged_advice(monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import MagicMock

    from bson import ObjectId

    client, store = make_client(monkeypatch)
    collection = MagicMock()
    collection.find.return_value.sort.return_value.limit.return_value.to_list = AsyncMock(
        return_value=[
            {
                "_id": ObjectId(),
                "question": "Synthetic review question",
                "status": "needs_review",
            }
        ]
    )
    store.db = SimpleNamespace(qa_log=collection)
    response = client.get("/review-queue")
    assert response.status_code == 200
    assert response.json()["cases"] == []
    assert response.json()["advice"][0]["question"] == "Synthetic review question"
    collection.find.assert_called_once_with(
        {"status": "needs_review"}, {"question": 1, "ts": 1, "kind": 1, "status": 1}
    )
    assert client.get("/review-queue", headers={"X-Test-Actor": "machine"}).status_code == 403
    assert client.get("/review-queue", headers={"X-Test-Actor": "stranger"}).status_code == 403
