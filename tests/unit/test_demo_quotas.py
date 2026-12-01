from collections import defaultdict
from types import SimpleNamespace
from unittest.mock import AsyncMock

import jwt
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pymongo.errors import DuplicateKeyError, ServerSelectionTimeoutError

from cold_chain.adapters.logbook import Logbook
from cold_chain.api.deps import demo_logbook_dep, logbook_dep
from evals.server import AuditSink, create_eval_app


class QuotaCollection:
    def __init__(self):
        self.usage = defaultdict(int)

    async def update_one(self, query, update, *, upsert):
        key = query["_id"]
        if self.usage[key] > query["used"]["$lte"]:
            raise DuplicateKeyError("limit")
        self.usage[key] += update["$inc"]["used"]


class QuotaBook(AuditSink):
    def __init__(self):
        super().__init__()
        self.book = Logbook(None, "test")
        self.book._db = SimpleNamespace(demo_quotas=QuotaCollection())
        self.global_reservations = 0

    async def reserve_demo_quota(self, *args):
        await self.book.reserve_demo_quota(*args)

    async def reserve_api_tokens(self, subject, amount, limit):
        assert subject == "public-demo"
        if self.global_reservations + amount > limit:
            raise HTTPException(429, "Global budget reached")
        self.global_reservations += amount


@pytest.fixture
def context():
    app = create_eval_app()
    app.state.api_settings.demo_trust_azure_ingress = True
    book = QuotaBook()
    app.dependency_overrides[logbook_dep] = lambda: book
    app.dependency_overrides[demo_logbook_dep] = lambda: book
    with TestClient(app) as client:
        yield client, book


def session(client, address="203.0.113.10"):
    headers = {"X-Forwarded-For": address}
    response = client.post("/auth/demo-session", headers=headers)
    assert response.status_code == 200, response.text
    headers["Authorization"] = "Bearer " + response.json()["access_token"]
    return headers


def ask(client, headers):
    return client.post("/compliance/ask", headers=headers, json={"question": "Fish commercial pressure"})


def test_minting_is_limited_and_leftmost_forwarded_addresses_cannot_bypass_it(context):
    client, _ = context
    for i in range(10):
        session(client, f"192.0.2.{i}, 203.0.113.10")
    blocked = client.post("/auth/demo-session", headers={"X-Forwarded-For": "198.51.100.9, 203.0.113.10"})
    assert blocked.status_code == 429 and int(blocked.headers["Retry-After"]) > 0
    session(client, "203.0.113.11")


def test_refreshing_cannot_exhaust_everyones_daily_allowance(context):
    client, book = context
    first = session(client)
    assert ask(client, first).status_code == 200
    assert ask(client, first).status_code == 429  # visitor ceiling
    assert ask(client, session(client)).status_code == 200
    assert ask(client, session(client)).status_code == 429  # network ceiling
    assert book.global_reservations == 200_000
    assert ask(client, session(client, "203.0.113.11")).status_code == 200
    assert book.global_reservations == 300_000


def test_global_cost_ceiling_still_applies_across_networks(context):
    client, book = context
    book.global_reservations = 900_000
    assert ask(client, session(client)).status_code == 200
    assert ask(client, session(client, "203.0.113.11")).status_code == 429
    assert book.global_reservations == 1_000_000


def test_signed_tokens_cannot_pool_other_networks_allowances(context):
    client, book = context
    headers = session(client)
    headers["X-Forwarded-For"] = "203.0.113.11"
    assert ask(client, headers).status_code == 401
    assert book.global_reservations == 0


def test_paid_minute_limit_covers_reports_and_multiple_sessions(context):
    client, _ = context
    a, b = session(client), session(client)
    body = {"kind": "ask", "title": "Demo", "steps": [], "final_answer": "Review evidence."}
    for _ in range(5):
        assert client.post("/export/decision-trace.pdf", headers=a, json=body).status_code == 200
    assert client.post("/export/decision-trace.pdf", headers=b, json=body).status_code == 429
    assert (
        client.post("/export/decision-trace.pdf", headers=session(client, "203.0.113.11"), json=body).status_code == 200
    )


def test_ipv6_rotation_within_a_subnet_keeps_the_same_quota(context):
    client, _ = context
    a, b = session(client, "2001:db8::1"), session(client, "2001:db8::ffff")
    claims = [jwt.decode(h["Authorization"][7:], options={"verify_signature": False}) for h in (a, b)]
    assert claims[0]["network"] == claims[1]["network"]
    assert "2001:db8" not in str(claims)


def test_direct_host_ignores_untrusted_forwarded_headers(context):
    client, _ = context
    client.app.state.api_settings.demo_trust_azure_ingress = False
    with TestClient(client.app, client=("203.0.113.20", 5000)) as direct:
        for i in range(10):
            session(direct, f"192.0.2.{i}")
        assert direct.post("/auth/demo-session", headers={"X-Forwarded-For": "192.0.2.99"}).status_code == 429


def test_bad_ingress_and_storage_failure_fail_closed(context):
    client, book = context
    for headers in ({}, {"X-Forwarded-For": "unknown"}):
        assert client.post("/auth/demo-session", headers=headers).status_code == 503
    book.book._db.demo_quotas.update_one = AsyncMock(side_effect=ServerSelectionTimeoutError("private host"))
    response = client.post("/auth/demo-session", headers={"X-Forwarded-For": "203.0.113.10"})
    assert response.status_code == 503 and "private host" not in response.text


async def test_daily_issuance_limit_and_next_window_recovery(context, monkeypatch):
    from datetime import UTC, datetime, timedelta

    from cold_chain.adapters import logbook

    _, book = context
    now = datetime(2026, 12, 1, 12, tzinfo=UTC)
    monkeypatch.setattr(logbook, "_now", lambda: now)
    for _ in range(60):
        await book.reserve_demo_quota("issue-day", "network", 1, 60, 86400)
    with pytest.raises(HTTPException) as error:
        await book.reserve_demo_quota("issue-day", "network", 1, 60, 86400)
    assert error.value.status_code == 429
    now += timedelta(days=1)
    await book.reserve_demo_quota("issue-day", "network", 1, 60, 86400)
