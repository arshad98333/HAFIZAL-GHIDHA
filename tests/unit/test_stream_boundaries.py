"""Provider completion and HTTP body deadlines without network calls."""

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

from cold_chain.adapters import k2_client as k2
from cold_chain.api import security


def frame(content=None, finish_reason=None):
    return (
        "data: " + json.dumps({"choices": [{"delta": {"content": content}, "finish_reason": finish_reason}]}) + "\n\n"
    )


@pytest.fixture
async def provider():
    client = k2.K2Client(SimpleNamespace(k2_api_key=None, k2_max_concurrency=1, k2_model="test"))
    client._enabled = True
    clients = []

    def respond(body):
        client._client = httpx.AsyncClient(
            base_url="https://test.invalid", transport=httpx.MockTransport(lambda req: httpx.Response(200, text=body))
        )
        clients.append(client._client)
        return client

    yield respond
    for http_client in clients:
        await http_client.aclose()


@pytest.mark.parametrize("reason", ["length", "content_filter", "tool_calls"])
async def test_provider_incomplete_finish_is_an_error(provider, reason):
    client = provider(frame("Partial advisory") + frame(finish_reason=reason) + "data: [DONE]\n\n")
    with pytest.raises(k2.K2Error):
        await client.complete([])


@pytest.mark.parametrize(
    "body",
    [
        frame("Partial advisory"),
        "data: [DONE]\n\n",
        "data: not-json\n\n",
        "data: []\n\n",
        'data: {"choices": [null]}\n\n',
    ],
)
async def test_provider_missing_or_malformed_completion_is_an_error(provider, body):
    with pytest.raises(k2.K2Error):
        await provider(body).complete([])


@pytest.mark.parametrize(
    "ending", [frame(finish_reason="stop"), "data: [DONE]\n\n", frame(finish_reason="stop") + "data: [DONE]\n\n"]
)
async def test_provider_clean_completion_stays_compatible(provider, ending):
    assert await provider(frame("Advisory answer.") + ending).complete([]) == "Advisory answer."


async def test_provider_output_limit_rejects_oversized_answer(provider):
    with pytest.raises(k2.K2Error):
        await provider(frame("a" * 25_000) + "data: [DONE]\n\n").complete([])


async def test_provider_overall_deadline_includes_waiting_for_capacity(provider, monkeypatch):
    client = provider(frame("Answer") + "data: [DONE]\n\n")
    monkeypatch.setattr(k2, "_STREAM_TIMEOUT_S", 0.01, raising=False)
    await client._sem.acquire()
    try:
        with pytest.raises(k2.K2Error, match="timed out"):
            await asyncio.wait_for(client.complete([]), timeout=0.2)
    finally:
        client._sem.release()


async def test_body_deadline_covers_all_chunks(monkeypatch):
    elapsed = 0.0
    reads = 0

    async def receive():
        nonlocal reads
        reads += 1
        return {"type": "http.request", "body": b"a", "more_body": reads == 1}

    async def delayed_receive(awaitable, *, timeout):
        nonlocal elapsed
        if timeout < 6:
            awaitable.close()
            raise TimeoutError
        elapsed += 6
        return await awaitable

    monkeypatch.setattr(security, "time", SimpleNamespace(monotonic=lambda: elapsed))
    monkeypatch.setattr(security, "asyncio", SimpleNamespace(wait_for=delayed_receive))
    app = AsyncMock()
    sent = []

    async def send(message):
        sent.append(message)

    middleware = security.RequestBoundaryMiddleware(app, max_body_bytes=1024)
    await middleware({"type": "http", "scheme": "http"}, receive, send)

    assert [message["status"] for message in sent if message["type"] == "http.response.start"] == [408]
    app.assert_not_awaited()
