"""Request metadata and advisory stream outcomes, without request or answer text."""

from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from cold_chain.observability.telemetry import JsonFormatter, request_id_context

log = logging.getLogger(__name__)


def configure_api_logging() -> None:
    logger = logging.getLogger("cold_chain")
    if not any(getattr(handler, "api_console", False) for handler in logger.handlers):
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        handler.api_console = True
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


class AdvisoryStream:
    """Read only server-generated status fields; retain at most one bounded frame."""

    def __init__(self, started: float):
        self.started = started
        self.buffer = b""
        self.discarding = False
        self.done = False
        self.status = "incomplete"
        self.first_answer_s = None
        self.identifier_check = None
        self.retries = 0
        self.parse_error = False

    def feed(self, chunk: bytes) -> None:
        self.buffer += chunk
        while b"\n\n" in self.buffer:
            frame, self.buffer = self.buffer.split(b"\n\n", 1)
            if self.discarding or len(frame) > 262_144:
                self.discarding = False
                self.parse_error = True
                continue
            try:
                lines = frame.decode("utf-8").splitlines()
                event = next(line[7:] for line in lines if line.startswith("event: "))
                data = json.loads(next(line[6:] for line in lines if line.startswith("data: ")))
                if not isinstance(data, dict):
                    raise ValueError("Invalid event")
                if event == "step_delta" and data.get("delta") and self.first_answer_s is None:
                    self.first_answer_s = round(time.perf_counter() - self.started, 6)
                elif event == "final":
                    self.status = (
                        data.get("status")
                        if data.get("status") in {"succeeded", "needs_review", "failed"}
                        else "incomplete"
                    )
                elif event == "eval":
                    value = data.get("all_verified")
                    self.identifier_check = value if isinstance(value, bool) else None
                elif event == "rate_limited":
                    self.retries += 1
                elif event == "done":
                    self.done = True
            except (ValueError, StopIteration, UnicodeError):
                self.parse_error = True
        if len(self.buffer) > 262_144:
            self.buffer = self.buffer[-1:]
            self.discarding = True
            self.parse_error = True


class RequestTelemetryMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = time.perf_counter()
        request_id = str(uuid.uuid4())
        token = request_id_context.set(request_id)
        scope.setdefault("state", {})["request_id"] = request_id
        status, complete, streaming, outcome = 500, False, False, "failed"
        stream = AdvisoryStream(started)

        async def observed_send(message: Message) -> None:
            nonlocal status, complete, streaming
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = list(message.get("headers", []))
                streaming = any(k.lower() == b"content-type" and b"text/event-stream" in v for k, v in headers)
                headers.append((b"x-request-id", request_id.encode()))
                message = {**message, "headers": headers}
            await send(message)
            if message["type"] == "http.response.body":
                if streaming:
                    stream.feed(message.get("body", b""))
                complete = not message.get("more_body", False)

        try:
            await self.app(scope, receive, observed_send)
            if complete and status < 500:
                outcome = "completed"
            if streaming and (not stream.done or stream.status in {"incomplete", "failed"}):
                outcome = "failed"
        except asyncio.CancelledError:
            outcome = "cancelled"
            raise
        finally:
            route = getattr(scope.get("route"), "path", "unmatched")
            fields = {
                "event": "http_request",
                "entry_point": "api",
                "request_id": request_id,
                "method": scope["method"]
                if scope["method"] in {"GET", "POST", "OPTIONS", "HEAD", "PUT", "DELETE", "PATCH"}
                else "OTHER",
                "route": route,
                "status": status,
                "outcome": outcome,
                "duration_s": round(time.perf_counter() - started, 6),
                "response_complete": complete,
            }
            if streaming:
                fields.update(
                    {
                        "advisory_status": stream.status,
                        "stream_done": stream.done,
                        "first_answer_s": stream.first_answer_s,
                        "identifier_check": stream.identifier_check,
                        "retries": stream.retries,
                        "telemetry_parse_error": stream.parse_error,
                    }
                )
            log.info("http_request", extra={"extra_fields": fields})
            request_id_context.reset(token)
