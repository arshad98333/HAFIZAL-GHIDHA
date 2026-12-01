"""Optional K2 client for Ask and LiveOps, using OpenAI-compatible SSE.

A process-wide client shares its connection pool and concurrency limit
across requests. Retries are limited to failures before any content is sent."""

from __future__ import annotations

import asyncio
import json
import random
import time
from collections.abc import AsyncIterator
from contextlib import aclosing
from types import TracebackType
from typing import Literal, TypedDict

import httpx

from cold_chain.config import Settings
from cold_chain.observability.telemetry import get_logger

log = get_logger(__name__)


class K2Delta(TypedDict):
    type: Literal["delta"]
    text: str


class K2RateLimited(TypedDict):
    type: Literal["rate_limited"]
    attempt: int
    wait_s: float
    reason: str


K2StreamEvent = K2Delta | K2RateLimited

# K2's account tier is low-RPM -- confirmed by request (see module docstring).
# A 429 here is an expected, routine condition, not an outage; retry with
# backoff before yielding any content rather than failing the whole step on
# the first rate-limit response. Once streaming has actually started (first
# byte received), a failure is NOT retried here -- resending would duplicate
# partial output the caller may already have shown the user; the caller
# surfaces that as a step_error instead.
_MAX_CONNECT_ATTEMPTS = 5
_BACKOFF_BASE_S = 2.0
_BACKOFF_MAX_S = 30.0
_STREAM_TIMEOUT_S = 180.0
_MAX_OUTPUT_CHARS = 20_000


class K2Error(RuntimeError):
    """K2 endpoint unreachable, unauthorized, or returned a malformed stream."""


def _retry_after_seconds(resp: httpx.Response, attempt: int) -> float:
    header = resp.headers.get("retry-after")
    if header:
        try:
            return max(0.5, float(header))
        except ValueError:
            pass
    backoff = min(_BACKOFF_MAX_S, _BACKOFF_BASE_S * (2 ** (attempt - 1)))
    return backoff + random.uniform(0, backoff * 0.25)


class K2Client:
    """MBZUAI K2-Think-v2, called only by the compliance Q&A chat. Disabled
    (raises ``K2Error`` on first use) if ``K2_API_KEY`` is unset -- callers
    should check ``.enabled`` before starting a conversation rather than
    relying on the exception alone, so the API can report a clean 503
    instead of a mid-stream failure."""

    def __init__(self, settings: Settings):
        self._settings = settings
        self.model_name = settings.k2_model
        self._enabled = bool(settings.k2_api_key)
        self._sem = asyncio.Semaphore(max(1, settings.k2_max_concurrency))
        self._client: httpx.AsyncClient | None = None
        if self._enabled:
            self._client = httpx.AsyncClient(
                base_url=settings.k2_base_url.rstrip("/"),
                headers={
                    "Authorization": f"Bearer {settings.k2_api_key}",
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
                timeout=httpx.Timeout(180.0, connect=15.0),
            )

    @property
    def enabled(self) -> bool:
        return self._enabled

    async def __aenter__(self) -> K2Client:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        if self._client is not None:
            await self._client.aclose()

    async def stream_chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.2,
    ) -> AsyncIterator[K2StreamEvent]:
        deadline = time.monotonic() + _STREAM_TIMEOUT_S
        async with aclosing(self._stream_chat(messages, temperature=temperature)) as stream:
            while True:
                try:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise TimeoutError
                    event = await asyncio.wait_for(anext(stream), timeout=remaining)
                except StopAsyncIteration:
                    return
                except TimeoutError as exc:
                    raise K2Error("Model provider response timed out.") from exc
                yield event

    async def _stream_chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float,
    ) -> AsyncIterator[K2StreamEvent]:
        """Yield text deltas and retry notices from the K2 stream.

        Retry connection failures, 429s, and 5xx responses before the first
        text delta. Once content is emitted, raise K2Error instead of replaying it."""
        if not self._enabled or self._client is None:
            raise K2Error("K2 is not configured (K2_API_KEY unset)")

        payload = {
            "model": self._settings.k2_model,
            "messages": messages,
            "stream": True,
            "temperature": temperature,
            "max_tokens": 2048,
        }

        async with self._sem:
            attempt = 0
            while True:
                attempt += 1
                started_yielding = False
                has_content = False
                output_chars = 0
                try:
                    async with self._client.stream("POST", "/chat/completions", json=payload) as resp:
                        if resp.status_code == 429 or resp.status_code >= 500:
                            wait_s = _retry_after_seconds(resp, attempt)
                            reason = f"Upstream HTTP {resp.status_code}"
                            if attempt >= _MAX_CONNECT_ATTEMPTS:
                                raise K2Error(f"K2 rate-limited/unavailable after {attempt} attempts: {reason}")
                            log.warning(
                                "K2 rate-limited or unavailable, retrying",
                                extra={"extra_fields": {"attempt": attempt, "wait_s": wait_s, "reason": reason}},
                            )
                            yield K2RateLimited(type="rate_limited", attempt=attempt, wait_s=wait_s, reason=reason)
                            await asyncio.sleep(wait_s)
                            continue
                        if resp.status_code >= 400:
                            raise K2Error(f"Model provider request failed (HTTP {resp.status_code}).")

                        async for line in resp.aiter_lines():
                            line = line.strip()
                            if not line or not line.startswith("data:"):
                                continue
                            data = line[len("data:") :].strip()
                            if data == "[DONE]":
                                if not has_content:
                                    raise K2Error("Model provider returned an empty response.")
                                return
                            try:
                                chunk = json.loads(data)
                            except json.JSONDecodeError as exc:
                                raise K2Error("Model provider returned malformed stream data.") from exc
                            if not isinstance(chunk, dict) or "error" in chunk:
                                raise K2Error("Model provider returned malformed stream data.")
                            choices = chunk.get("choices", [])
                            if not isinstance(choices, list):
                                raise K2Error("Model provider returned malformed stream data.")
                            if not choices:
                                continue
                            choice = choices[0]
                            if not isinstance(choice, dict):
                                raise K2Error("Model provider returned malformed stream data.")
                            finish = choice.get("finish_reason")
                            if finish is not None and finish != "stop":
                                raise K2Error("Model provider did not complete the answer.")
                            delta = choice.get("delta") or {}
                            if not isinstance(delta, dict):
                                raise K2Error("Model provider returned malformed stream data.")
                            text = delta.get("content")
                            if text is not None and not isinstance(text, str):
                                raise K2Error("Model provider returned malformed stream data.")
                            if text:
                                output_chars += len(text)
                                if output_chars > _MAX_OUTPUT_CHARS:
                                    raise K2Error("Model provider response exceeded the output limit.")
                                has_content = has_content or bool(text.strip())
                                started_yielding = True
                                yield K2Delta(type="delta", text=text)
                            if finish == "stop":
                                if not has_content:
                                    raise K2Error("Model provider returned an empty response.")
                                return
                        raise K2Error("Model provider stream ended before completion.")
                except httpx.HTTPError as exc:
                    if started_yielding or attempt >= _MAX_CONNECT_ATTEMPTS:
                        raise K2Error("Model provider connection failed.") from exc
                    wait_s = _retry_after_seconds_from_exc(attempt)
                    log.warning(
                        "K2 connection error, retrying",
                        extra={"extra_fields": {"attempt": attempt, "wait_s": wait_s, "error": str(exc)}},
                    )
                    yield K2RateLimited(
                        type="rate_limited", attempt=attempt, wait_s=wait_s, reason="Provider connection failed"
                    )
                    await asyncio.sleep(wait_s)
                    continue

    async def complete(self, messages: list[dict[str, str]], *, temperature: float = 0.2) -> str:
        """Non-streaming convenience wrapper (collects the full stream,
        discarding rate_limited events). The live UI path uses
        ``stream_chat`` directly so it can surface those events; this exists
        for tests and any future non-streaming caller."""
        parts: list[str] = []
        async for event in self.stream_chat(messages, temperature=temperature):
            if event["type"] == "delta":
                parts.append(event["text"])
        return "".join(parts)


def _retry_after_seconds_from_exc(attempt: int) -> float:
    backoff = min(_BACKOFF_MAX_S, _BACKOFF_BASE_S * (2 ** (attempt - 1)))
    return backoff + random.uniform(0, backoff * 0.25)


_singleton: K2Client | None = None
_singleton_lock = asyncio.Lock()


async def get_k2_client(settings: Settings) -> K2Client:
    """Process-wide K2Client. See the module docstring's "Singleton, not
    per-request" note for why this must not be a fresh instance per request."""
    global _singleton
    if _singleton is not None:
        return _singleton
    async with _singleton_lock:
        if _singleton is None:
            _singleton = K2Client(settings)
        return _singleton
