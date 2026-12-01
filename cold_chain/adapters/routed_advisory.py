"""Run one advisory answer through the model router.

Three bounded techniques, each at most once per request:

1. Route: start on the tier chosen by ``domain.model_router.route``.
2. Fall back: if that model fails, try the other tier once.
3. Verify and escalate: if the fast model's answer fails ``accept`` (the
   citation-identifier check), ask the strong model once and keep its
   answer if it returns one.

The final answer is selected after validation. Callers may opt into draft
previews, which must be replaced when routing changes or the final answer arrives.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from typing import Any

from cold_chain.adapters.azure_advisory import AdvisoryError
from cold_chain.domain.model_router import RouteDecision
from cold_chain.observability.telemetry import get_logger

log = get_logger(__name__)


def _route_event(stage: str, model: str, decision: RouteDecision, reason: str | None = None) -> dict[str, Any]:
    return {
        "type": "route",
        "stage": stage,
        "model": model,
        "tier": decision.tier if model == decision.model else ("strong" if decision.tier == "fast" else "fast"),
        "reasons": [reason] if reason else list(decision.reasons),
    }


async def _collect(client: Any, messages: list[dict[str, str]], model: str) -> AsyncIterator[dict[str, Any]]:
    # Test doubles and older clients take only ``messages``; pass ``model``
    # only when it differs from the client's own default deployment.
    default = getattr(client, "model_name", model)
    kwargs = {} if model == default else {"model": model}
    async for event in client.stream_chat(messages, **kwargs):
        yield event


async def routed_stream(
    client: Any,
    messages: list[dict[str, str]],
    decision: RouteDecision,
    *,
    accept: Callable[[str], bool] | None = None,
    stream_preview: bool = False,
) -> AsyncIterator[dict[str, Any]]:
    yield _route_event("initial", decision.model, decision)

    candidates = [decision.model] + ([decision.alternate] if decision.alternate else [])
    text: str | None = None
    used: str | None = None
    last_error: AdvisoryError | None = None
    for index, model in enumerate(candidates):
        if index:
            yield _route_event("fallback", model, decision, "provider_error")
        parts: list[str] = []
        try:
            async for event in _collect(client, messages, model):
                if event["type"] == "delta":
                    parts.append(event["text"])
                    if stream_preview:
                        yield {"type": "preview", "text": event["text"]}
                else:
                    yield event
        except AdvisoryError as exc:
            last_error = exc
            continue
        text, used = "".join(parts), model
        break

    if text is None:
        assert last_error is not None
        raise last_error

    if (
        accept is not None
        and decision.tier == "fast"
        and decision.alternate
        and used == decision.model
        and text
        and not accept(text)
    ):
        yield _route_event("escalation", decision.alternate, decision, "citation_check_failed")
        parts = []
        try:
            async for event in _collect(client, messages, decision.alternate):
                if event["type"] == "delta":
                    parts.append(event["text"])
                    if stream_preview:
                        yield {"type": "preview", "text": event["text"]}
                else:
                    yield event
        except AdvisoryError as exc:
            log.warning(
                "model_escalation_failed",
                extra={"extra_fields": {"event": "model_escalation_failed", "error_type": type(exc).__name__}},
            )
        else:
            if "".join(parts):
                text = "".join(parts)

    if text:
        yield {"type": "delta", "text": text}
