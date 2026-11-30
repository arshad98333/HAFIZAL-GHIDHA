"""Benchmark adapters for configured models; credentials never enter artifacts."""

import asyncio
import os
import time
from dataclasses import dataclass

import httpx


@dataclass(frozen=True)
class ProviderConfig:
    name: str
    model: str
    endpoint: str
    key: str
    max_output_tokens: int = 2048
    timeout_s: float = 90
    attempts: int = 2

    def public(self):
        return {
            "name": self.name,
            "model": self.model,
            "endpoint": self.endpoint,
            "max_output_tokens": self.max_output_tokens,
            "timeout_s": self.timeout_s,
            "max_attempts": self.attempts,
            "temperature": 0,
            "cost_usd": None,
            "cost_note": "No verified account pricing; tokens reported, no invented dollar cost.",
        }


def configured_providers():
    return [
        ProviderConfig(
            "azure",
            os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-5.4-mini"),
            os.getenv("AZURE_OPENAI_ENDPOINT", "").rstrip("/") + "/openai/v1/responses",
            os.getenv("AZURE_OPENAI_API_KEY", ""),
        ),
        ProviderConfig(
            "k2",
            os.getenv("K2_MODEL", "MBZUAI-IFM/K2-Think-v2"),
            os.getenv("K2_BASE_URL", "https://api.k2think.ai/v1").rstrip("/") + "/chat/completions",
            os.getenv("K2_API_KEY", ""),
        ),
    ]


class Provider:
    def __init__(self, config, client):
        self.config = config
        self.client = client

    async def complete(self, messages):
        config = self.config
        started = time.perf_counter()
        events = []
        if not config.key:
            return {"error": "credentials_missing", "text": "", "usage": None, "attempts": [], "latency_s": 0}
        if config.name == "azure":
            body = {
                "model": config.model,
                "input": messages,
                "max_output_tokens": config.max_output_tokens,
                "temperature": 0,
            }
        else:
            body = {
                "model": config.model,
                "messages": messages,
                "max_tokens": config.max_output_tokens,
                "temperature": 0,
                "stream": False,
            }
        result = {"error": "unattempted", "text": "", "usage": None}
        for attempt in range(config.attempts):
            try:
                response = await self.client.post(
                    config.endpoint,
                    headers={"Authorization": "Bearer " + config.key},
                    json=body,
                    timeout=config.timeout_s,
                )
                events.append({"attempt": attempt + 1, "http_status": response.status_code})
                if not response.is_success:
                    result = {"error": f"http_{response.status_code}", "text": "", "usage": None}
                    if response.status_code not in {429, 500, 502, 503, 504}:
                        break
                else:
                    data = response.json()
                    usage = data.get("usage")
                    if config.name == "azure":
                        output_messages = [item for item in data.get("output", []) if item.get("type") == "message"]
                        final_messages = [item for item in output_messages if item.get("phase") == "final_answer"]
                        selected = (final_messages or [item for item in output_messages if not item.get("phase")])[-1:]
                        content = "".join(
                            part.get("text", "")
                            for item in selected
                            for part in item.get("content", [])
                            if part.get("type") == "output_text"
                        )
                        finish = data.get("status")
                    else:
                        choice = data.get("choices", [{}])[0]
                        content = choice.get("message", {}).get("content") or ""
                        finish = choice.get("finish_reason")
                        if usage is not None:
                            usage = {
                                "input_tokens": usage.get("prompt_tokens"),
                                "output_tokens": usage.get("completion_tokens"),
                                "total_tokens": usage.get("total_tokens"),
                            }
                    result = {"text": content, "usage": usage, "response_model": data.get("model"), "finish": finish}
                    if not content:
                        result["error"] = "empty_output"
                    elif finish not in {"completed", "stop"}:
                        result["error"] = "incomplete_output"
                    break
            except httpx.TimeoutException:
                result = {"error": "timeout", "text": "", "usage": None}
                events.append({"attempt": attempt + 1, "error": "timeout"})
            except httpx.TransportError as exc:
                # Exception messages may include URLs or auth material; only record type.
                result = {"error": type(exc).__name__, "text": "", "usage": None}
                events.append({"attempt": attempt + 1, "error": type(exc).__name__})
            except (ValueError, KeyError, IndexError, TypeError):
                result = {"error": "malformed_provider_response", "text": "", "usage": None}
                break
            if attempt + 1 < config.attempts:
                await asyncio.sleep(2**attempt)
        return {**result, "attempts": events, "latency_s": time.perf_counter() - started}
