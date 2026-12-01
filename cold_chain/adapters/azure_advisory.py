"""Azure Responses adapter for the advisory SSE routes."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import AsyncIterator
from contextvars import ContextVar
from typing import Literal, TypedDict

import httpx

from cold_chain.config import RuntimeSettings
from cold_chain.observability.telemetry import get_logger, log_extra, request_id_context

log = get_logger(__name__)
last_usage: ContextVar[dict | None] = ContextVar("advisory_usage", default=None)


class AdvisoryDelta(TypedDict):
    type: Literal["delta"]
    text: str


class AdvisoryRetry(TypedDict):
    type: Literal["rate_limited"]
    attempt: int
    wait_s: float
    reason: str


AdvisoryEvent = AdvisoryDelta | AdvisoryRetry


class AdvisoryError(RuntimeError):
    """The advisory provider is unconfigured, unreachable, or returned an unusable answer."""


class AzureAdvisoryClient:
    def __init__(self, settings: RuntimeSettings):
        self.enabled = bool(settings.azure_api_key)
        self.model_name = settings.azure_deployment
        self.strong_model_name = settings.azure_strong_deployment or None
        self._endpoint = settings.azure_endpoint.rstrip("/") + "/openai/v1/responses"
        self._key = settings.azure_api_key.get_secret_value() if settings.azure_api_key else ""
        self._sem = asyncio.Semaphore(max(1, settings.azure_max_concurrency))
        self._client = httpx.AsyncClient(timeout=httpx.Timeout(60, connect=10))

    async def aclose(self) -> None:
        await self._client.aclose()

    async def stream_chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.2,
        model: str | None = None,
        max_output_tokens: int = 2048,
        max_attempts: int = 2,
    ) -> AsyncIterator[AdvisoryEvent]:
        last_usage.set(None)
        try:
            async with asyncio.timeout(60):
                async for event in self._stream_chat(
                    messages,
                    temperature=temperature,
                    model=model or self.model_name,
                    max_output_tokens=max_output_tokens,
                    max_attempts=max_attempts,
                ):
                    yield event
        except TimeoutError as exc:
            raise AdvisoryError("The advisory provider timed out. Please retry later.") from exc

    async def _stream_chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float,
        model: str,
        max_output_tokens: int,
        max_attempts: int,
    ) -> AsyncIterator[AdvisoryEvent]:
        if not self.enabled:
            raise AdvisoryError("The advisory provider is not configured.")
        async with self._sem:
            for attempt in range(max_attempts):
                started = time.perf_counter()
                outcome, usage, http_status = "failed", None, None
                streamed = False
                wait_s = 1.0
                try:
                    async with self._client.stream(
                        "POST",
                        self._endpoint,
                        headers={"api-key": self._key, "x-client-request-id": request_id_context.get()},
                        json={
                            "model": model,
                            "input": messages,
                            "max_output_tokens": max_output_tokens,
                            "stream": True,
                        },
                    ) as response:
                        http_status = response.status_code
                        response.raise_for_status()
                        streamed = False
                        data = {}
                        phases = {}
                        if "text/event-stream" in response.headers.get("content-type", ""):
                            async for line in response.aiter_lines():
                                if not line.startswith("data:") or line[5:].strip() == "[DONE]":
                                    continue
                                item = json.loads(line[5:])
                                kind = item.get("type")
                                if kind == "response.output_item.added":
                                    phases[item["output_index"]] = item["item"].get("phase")
                                elif (
                                    kind == "response.output_text.delta"
                                    and phases.get(item.get("output_index")) != "commentary"
                                ):
                                    streamed = True
                                    yield {"type": "delta", "text": item["delta"]}
                                elif kind == "response.completed":
                                    data = item["response"]
                                elif kind in {"error", "response.failed", "response.incomplete"}:
                                    raise AdvisoryError(
                                        "The advisory provider did not return a complete answer. Please retry."
                                    )
                        else:
                            await response.aread()
                            data = response.json()
                    raw_usage = data.get("usage")
                    if isinstance(raw_usage, dict):
                        usage = {
                            key: value
                            for key in ("input_tokens", "output_tokens", "total_tokens")
                            if type(value := raw_usage.get(key)) is int and value >= 0
                        }
                        cached = (raw_usage.get("input_tokens_details") or {}).get("cached_tokens")
                        if type(cached) is int and cached >= 0:
                            usage["cached_tokens"] = cached
                    output = [item for item in data.get("output", []) if item.get("type") == "message"]
                    final = [item for item in output if item.get("phase") == "final_answer"]
                    selected = (final or [item for item in output if not item.get("phase")])[-1:]
                    text = "".join(
                        part.get("text", "")
                        for item in selected
                        for part in item.get("content", [])
                        if part.get("type") == "output_text"
                    )
                    if data.get("status") != "completed" or not (text or streamed):
                        raise AdvisoryError("The advisory provider did not return a complete answer. Please retry.")
                    outcome = "completed"
                    last_usage.set(usage)
                    if not streamed:
                        yield {"type": "delta", "text": text}
                    return
                except httpx.HTTPStatusError as exc:
                    if streamed:
                        raise AdvisoryError("The advisory stream was interrupted. Please retry.") from exc
                    try:
                        wait_s = min(30.0, max(1.0, float(exc.response.headers.get("Retry-After", "1"))))
                    except ValueError:
                        wait_s = 1.0
                    if exc.response.status_code not in {429, 500, 502, 503, 504} or attempt == max_attempts - 1:
                        raise AdvisoryError("The advisory provider is unavailable. Please retry later.") from exc
                except httpx.TransportError as exc:
                    if streamed or attempt == max_attempts - 1:
                        raise AdvisoryError("The advisory provider could not be reached. Please retry later.") from exc
                except (ValueError, TypeError, KeyError, AttributeError) as exc:
                    raise AdvisoryError("The advisory provider returned an invalid response.") from exc
                finally:
                    log_extra(
                        log,
                        logging.INFO,
                        "provider_attempt",
                        event="provider_attempt",
                        entry_point="api",
                        provider="azure",
                        model=model,
                        attempt=attempt + 1,
                        outcome=outcome,
                        http_status=http_status,
                        duration_s=round(time.perf_counter() - started, 6),
                        usage=usage,
                    )
                yield {
                    "type": "rate_limited",
                    "attempt": attempt + 1,
                    "wait_s": wait_s,
                    "reason": "Provider temporarily unavailable",
                }
                await asyncio.sleep(wait_s)
