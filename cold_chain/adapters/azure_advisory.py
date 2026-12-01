"""Azure Responses adapter for the advisory SSE routes."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import AsyncIterator

import httpx

from cold_chain.adapters.k2_client import K2Error, K2StreamEvent
from cold_chain.config import Settings
from cold_chain.observability.telemetry import get_logger, log_extra, request_id_context

log = get_logger(__name__)


class AzureAdvisoryClient:
    def __init__(self, settings: Settings):
        self.enabled = bool(settings.azure_api_key)
        self.model_name = settings.azure_deployment
        self._endpoint = settings.azure_endpoint.rstrip("/") + "/openai/v1/responses"
        self._key = settings.azure_api_key.get_secret_value() if settings.azure_api_key else ""
        self._sem = asyncio.Semaphore(settings.k2_max_concurrency)
        self._client = httpx.AsyncClient(timeout=httpx.Timeout(60, connect=10))

    async def aclose(self) -> None:
        await self._client.aclose()

    async def stream_chat(
        self, messages: list[dict[str, str]], *, temperature: float = 0.2
    ) -> AsyncIterator[K2StreamEvent]:
        try:
            async with asyncio.timeout(150):
                async for event in self._stream_chat(messages, temperature=temperature):
                    yield event
        except TimeoutError as exc:
            raise K2Error("The advisory provider timed out. Please retry later.") from exc

    async def _stream_chat(self, messages: list[dict[str, str]], *, temperature: float) -> AsyncIterator[K2StreamEvent]:
        if not self.enabled:
            raise K2Error("The advisory provider is not configured.")
        async with self._sem:
            for attempt in range(2):
                started = time.perf_counter()
                outcome, usage, http_status = "failed", None, None
                try:
                    response = await self._client.post(
                        self._endpoint,
                        headers={"api-key": self._key, "x-client-request-id": request_id_context.get()},
                        json={
                            "model": self.model_name,
                            "input": messages,
                            "max_output_tokens": 2048,
                            "temperature": temperature,
                        },
                    )
                    http_status = response.status_code
                    response.raise_for_status()
                    data = response.json()
                    raw_usage = data.get("usage")
                    if isinstance(raw_usage, dict):
                        usage = {
                            key: value
                            for key in ("input_tokens", "output_tokens", "total_tokens")
                            if type(value := raw_usage.get(key)) is int and value >= 0
                        }
                    output = [item for item in data.get("output", []) if item.get("type") == "message"]
                    final = [item for item in output if item.get("phase") == "final_answer"]
                    selected = (final or [item for item in output if not item.get("phase")])[-1:]
                    text = "".join(
                        part.get("text", "")
                        for item in selected
                        for part in item.get("content", [])
                        if part.get("type") == "output_text"
                    )
                    if data.get("status") != "completed" or not text:
                        raise K2Error("The advisory provider did not return a complete answer. Please retry.")
                    outcome = "completed"
                    yield {"type": "delta", "text": text}
                    return
                except httpx.HTTPStatusError as exc:
                    if exc.response.status_code not in {429, 500, 502, 503, 504} or attempt == 1:
                        raise K2Error("The advisory provider is unavailable. Please retry later.") from exc
                except httpx.TransportError as exc:
                    if attempt == 1:
                        raise K2Error("The advisory provider could not be reached. Please retry later.") from exc
                except (ValueError, TypeError, KeyError, AttributeError) as exc:
                    raise K2Error("The advisory provider returned an invalid response.") from exc
                finally:
                    log_extra(
                        log,
                        logging.INFO,
                        "provider_attempt",
                        event="provider_attempt",
                        entry_point="api",
                        provider="azure",
                        model=self.model_name,
                        attempt=attempt + 1,
                        outcome=outcome,
                        http_status=http_status,
                        duration_s=round(time.perf_counter() - started, 6),
                        usage=usage,
                    )
                yield {
                    "type": "rate_limited",
                    "attempt": attempt + 1,
                    "wait_s": 1.0,
                    "reason": "Provider temporarily unavailable",
                }
                await asyncio.sleep(1)
