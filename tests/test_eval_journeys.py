"""HTTP contract journeys with a scripted provider, never model-quality scores."""

import json

import pytest
from fastapi.testclient import TestClient

from evals.server import ACCESS_TOKEN, ADMIN_TOKEN, create_eval_app


@pytest.fixture
def client():
    with TestClient(create_eval_app()) as client:
        yield client


def frames(response):
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    return [
        (frame.splitlines()[0][7:], json.loads(frame.splitlines()[1][6:]))
        for frame in response.text.strip().split("\n\n")
    ]


@pytest.mark.parametrize("kind", ["ask", "liveops"])
@pytest.mark.parametrize(
    "question,status",
    [
        ("Commercial pressure on fish", "succeeded"),
        ("invented citation", "needs_review"),
        ("provider failure", "failed"),
        ("empty response", "failed"),
    ],
)
def test_stream_to_audit_journey(client, kind, question, status):
    headers = {"Authorization": f"Bearer {ACCESS_TOKEN}"}
    if kind == "ask":
        path, payload = "/compliance/ask", {"question": question, "jurisdiction": "AE"}
    else:
        payload = client.post("/liveops/scenario").json()
        payload.update(
            product="finfish_seafood",
            readings_c=[10] * 20,
            interval_min=15,
            days_since_production=0,
            sensor_fault=False,
            disposition="accept",
            officer_note=question,
        )
        path = "/liveops/narrate"
    events = frames(client.post(path, json=payload, headers=headers))
    assert events[0][0] == "context"
    assert events[-1][0] == "done"
    final = [data for event, data in events if event == "final"]
    assert len(final) == 1 and final[0]["status"] == status
    record = client.app.state.eval_audit.records[-1]
    assert record["status"] == status
    if kind == "liveops":
        assert record["scenario"]["disposition"] == "reject"
        assert record["scenario"]["source"] == "client_supplied"


@pytest.mark.parametrize(
    "path,method",
    [
        ("/jobs", "get"),
        ("/ledger", "get"),
        ("/coverage", "get"),
        ("/waves/1/records", "get"),
        ("/waves/1/plan", "post"),
    ],
)
def test_reader_cannot_operate_pipeline_or_read_corpus(client, path, method):
    assert getattr(client, method)(path).status_code == 401
    assert getattr(client, method)(path, headers={"Authorization": f"Bearer {ACCESS_TOKEN}"}).status_code == 403


def test_operator_cannot_enable_pipeline_by_request(client):
    assert client.post("/waves/1/plan", headers={"Authorization": f"Bearer {ADMIN_TOKEN}"}).status_code == 503


@pytest.mark.parametrize(
    "field,value",
    [
        ("product", "unknown"),
        ("jurisdiction", "US"),
        ("artifact_type", "html"),
        ("fault_mode", "unknown"),
        ("seed", "not-a-number"),
    ],
)
def test_simulation_rejects_invalid_categories(client, field, value):
    assert client.post("/simulate", json={field: value}).status_code == 422


def test_answer_to_pdf_journey(client):
    headers = {"Authorization": f"Bearer {ACCESS_TOKEN}"}
    events = frames(
        client.post(
            "/compliance/ask", json={"question": "Fish commercial pressure", "jurisdiction": "AE"}, headers=headers
        )
    )
    final = next(data for event, data in events if event == "final")
    response = client.post(
        "/export/decision-trace.pdf",
        headers=headers,
        json={
            "kind": "ask",
            "title": "Fish commercial pressure",
            "jurisdiction": "AE",
            "steps": [],
            "final_answer": final["answer"],
            "citation_eval": {"all_verified": True},
        },
    )
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF-") and b"%%EOF" in response.content[-100:]


def test_request_limit_and_security_headers(client):
    client.app.state.api_settings.requests_per_minute = 1
    headers = {"Authorization": f"Bearer {ACCESS_TOKEN}"}
    assert client.post("/compliance/ask", json={"question": "Fish safety"}, headers=headers).status_code == 200
    response = client.post("/compliance/ask", json={"question": "Fish safety"}, headers=headers)
    assert response.status_code == 429 and response.headers["retry-after"] == "60"
    assert response.headers["x-content-type-options"] == "nosniff"
