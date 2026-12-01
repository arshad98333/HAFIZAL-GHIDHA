import asyncio
import json
import logging
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

from cold_chain.adapters.azure_advisory import AzureAdvisoryClient
from cold_chain.api.routes.compliance import _run_chain
from cold_chain.api.schemas import AskRequest
from cold_chain.config import Settings
from cold_chain.observability.api import AdvisoryStream, RequestTelemetryMiddleware, configure_api_logging
from cold_chain.observability.telemetry import JsonFormatter, request_id_context


def frame(event, data):
    return f"event: {event}\ndata: {json.dumps(data)}\n\n".encode()


def test_api_logging_preserves_parent_sinks_and_has_one_console_handler(caplog):
    logger = logging.getLogger("cold_chain")
    handlers, level, propagate = logger.handlers[:], logger.level, logger.propagate
    try:
        configure_api_logging()
        configure_api_logging()
        logging.getLogger("cold_chain.audit_probe").warning("sink_probe")
        assert sum(getattr(handler, "api_console", False) for handler in logger.handlers) == 1
        assert any(record.getMessage() == "sink_probe" for record in caplog.records)
    finally:
        logger.handlers, logger.level, logger.propagate = handlers, level, propagate


@pytest.mark.parametrize(
    "status,done,outcome",
    [
        ("succeeded", True, "completed"),
        ("needs_review", True, "completed"),
        ("failed", True, "failed"),
        ("succeeded", False, "failed"),
    ],
)
async def test_stream_outcomes_are_distinct_from_http_success(caplog, status, done, outcome):
    caplog.set_level(logging.INFO, logger="cold_chain.observability.api")
    messages = []

    async def app(scope, receive, send):
        scope["route"] = SimpleNamespace(path="/compliance/ask")
        await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", b"text/event-stream")]})
        body = (
            frame("step_delta", {"delta": "PRIVATE_ANSWER"})
            + frame("eval", {"all_verified": True})
            + frame("rate_limited", {})
            + frame("final", {"status": status, "answer": "PRIVATE_ANSWER"})
        )
        if done:
            body += frame("done", {})
        for offset in range(0, len(body), 7):
            await send({"type": "http.response.body", "body": body[offset : offset + 7], "more_body": True})
        await send({"type": "http.response.body", "body": b"", "more_body": False})

    await RequestTelemetryMiddleware(app)(
        {"type": "http", "method": "POST", "path": "/secret", "query_string": b"token=PRIVATE_TOKEN"},
        AsyncMock(),
        AsyncMock(side_effect=messages.append),
    )
    record = caplog.records[-1]
    fields = record.extra_fields
    assert fields["status"] == 200 and fields["outcome"] == outcome
    assert fields["identifier_check"] is True and fields["retries"] == 1
    assert fields["first_answer_s"] >= 0 and fields["route"] == "/compliance/ask"
    assert dict(messages[0]["headers"])[b"x-request-id"].decode() == fields["request_id"]
    assert request_id_context.get() == ""
    assert "PRIVATE" not in JsonFormatter().format(record)


async def test_request_ids_are_isolated_and_cancelled_streams_report_failure(caplog):
    caplog.set_level(logging.INFO, logger="cold_chain.observability.api")
    ids = []

    async def app(scope, receive, send):
        initial = request_id_context.get()
        await asyncio.sleep(0)
        assert request_id_context.get() == initial
        ids.append(initial)
        raise asyncio.CancelledError

    results = await asyncio.gather(
        *(
            RequestTelemetryMiddleware(app)({"type": "http", "method": "GET"}, AsyncMock(), AsyncMock())
            for _ in range(3)
        ),
        return_exceptions=True,
    )
    assert all(isinstance(result, asyncio.CancelledError) for result in results)
    assert len(set(ids)) == 3 and request_id_context.get() == ""
    assert all(record.extra_fields["outcome"] == "cancelled" for record in caplog.records)


def test_oversized_or_invalid_frames_do_not_break_the_response():
    stream = AdvisoryStream(time.perf_counter())
    stream.feed(b"x" * 300_000)
    assert len(stream.buffer) <= 1
    stream.feed(b"\n\n" + b"event: eval\ndata: []\n\n" + frame("done", {}))
    assert stream.done and stream.parse_error
    assert stream.identifier_check is None


@pytest.mark.parametrize("fails", [False, True])
async def test_audit_storage_has_an_explicit_sanitized_outcome(caplog, fails):
    caplog.set_level(logging.INFO, logger="cold_chain.api.routes.compliance")

    async def stream(messages):
        yield {"type": "delta", "text": "Ask a qualified officer."}

    book = SimpleNamespace(
        write_qa_log=AsyncMock(side_effect=RuntimeError("mongodb://PRIVATE_PASSWORD") if fails else None)
    )
    events = [
        event
        async for event in _run_chain(
            AskRequest(question="Fish documentation?"), SimpleNamespace(stream_chat=stream), book
        )
    ]
    assert "event: done" in events[-1]
    record = next(r for r in caplog.records if r.getMessage() == "audit_write")
    assert record.extra_fields["status"] == ("failed" if fails else "saved")
    assert "PRIVATE_PASSWORD" not in JsonFormatter().format(record)


async def test_provider_logs_usage_without_prompt_or_credentials(env_settings, caplog):
    caplog.set_level(logging.INFO, logger="cold_chain.adapters.azure_advisory")
    client = AzureAdvisoryClient(Settings(azure_api_key="PRIVATE_KEY", _env_file=None))
    await client.aclose()
    token = request_id_context.set("test-correlation")

    def respond(request):
        assert request.headers["x-client-request-id"] == "test-correlation"
        return httpx.Response(
            200,
            json={
                "status": "completed",
                "usage": {"input_tokens": 10, "output_tokens": 20, "total_tokens": 30, "private": "PRIVATE_VALUE"},
                "output": [{"type": "message", "content": [{"type": "output_text", "text": "PRIVATE_ANSWER"}]}],
            },
        )

    client._client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
    try:
        [event async for event in client.stream_chat([{"role": "user", "content": "PRIVATE_PROMPT"}])]
        record = next(r for r in caplog.records if r.getMessage() == "provider_attempt")
        formatted = JsonFormatter().format(record)
        assert "PRIVATE" not in formatted and '"request_id": "test-correlation"' in formatted
        assert record.extra_fields["usage"]["total_tokens"] == 30
        assert record.extra_fields["outcome"] == "completed"
    finally:
        request_id_context.reset(token)
        await client.aclose()
