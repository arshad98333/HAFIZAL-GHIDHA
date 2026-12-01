"""Stream an advisory compliance answer and record its audit log.

SSE events include step output, retry notices, and citation-ID checks.
Audit persistence is attempted after the final answer is sent."""

from __future__ import annotations

import json
import time
from collections.abc import AsyncIterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request
from starlette.responses import StreamingResponse

from cold_chain.adapters import k2_client as k2
from cold_chain.adapters import logbook as lb
from cold_chain.api.deps import k2_dep, logbook_dep
from cold_chain.api.schemas import AskRequest
from cold_chain.domain import compliance_qa as qa
from cold_chain.observability.telemetry import get_logger

log = get_logger(__name__)

router = APIRouter(prefix="/compliance", tags=["compliance"])


def _sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def _run_chain(
    req: AskRequest,
    client: k2.K2Client,
    book: lb.Logbook,
    actor: dict[str, str] | None = None,
) -> AsyncIterator[str]:
    retrieval_started = time.perf_counter()
    ctx = qa.retrieve(req.question, jurisdiction=req.jurisdiction, product=req.product)
    context_block = qa.format_context_block(ctx)
    log.info(
        "retrieval_completed",
        extra={
            "extra_fields": {
                "event": "retrieval_completed",
                "entry_point": "api",
                "kind": "ask",
                "duration_s": round(time.perf_counter() - retrieval_started, 6),
                "rule_count": len(ctx.rules),
                "rule_ids": [rule["rule_id"] for rule in ctx.rules],
                "has_citation": ctx.citation is not None,
                "product_mismatch": ctx.product_mismatch,
            }
        },
    )

    yield _sse(
        "context",
        {
            "model": getattr(client, "model_name", "scripted"),
            "jurisdiction": ctx.jurisdiction,
            "product": ctx.product,
            "requested_product": ctx.requested_product,
            "product_mismatch": ctx.product_mismatch,
            "matched_rule_ids": [r["rule_id"] for r in ctx.rules],
            "has_citation": ctx.citation is not None,
        },
    )

    step_records: list[dict[str, Any]] = []
    prior_outputs: dict[str, str] = {}
    overall_status = "succeeded"
    error_message: str | None = None
    total_retries = 0

    for step_id, title in qa.STEPS:
        yield _sse("step_start", {"id": step_id, "title": title})
        messages = qa.build_step_messages(
            step_id,
            question=req.question,
            context_block=context_block,
            prior_outputs=prior_outputs,
        )
        parts: list[str] = []
        try:
            async for event in client.stream_chat(messages):
                if event["type"] == "rate_limited":
                    total_retries += 1
                    yield _sse(
                        "rate_limited",
                        {
                            "id": step_id,
                            "attempt": event["attempt"],
                            "wait_s": event["wait_s"],
                            "reason": event["reason"],
                        },
                    )
                else:
                    parts.append(event["text"])
                    yield _sse("step_delta", {"id": step_id, "delta": event["text"]})
        except k2.K2Error as exc:
            error_message = str(exc)
            overall_status = "failed"
            yield _sse("step_error", {"id": step_id, "title": title, "error": error_message})
            step_records.append({"id": step_id, "title": title, "output": "".join(parts), "error": error_message})
            break

        output = "".join(parts)
        prior_outputs[step_id] = output
        step_records.append({"id": step_id, "title": title, "output": output, "error": None})
        yield _sse("step_done", {"id": step_id, "title": title, "output": output})

    final_answer = prior_outputs.get(qa.STEP_SYNTHESIS, "")
    citation_eval = qa.evaluate_citations(final_answer, ctx) if final_answer else None
    if not final_answer and overall_status == "succeeded":
        overall_status = "failed"
        error_message = "Model provider returned no answer."
    elif citation_eval is not None and not citation_eval.all_verified:
        overall_status = "needs_review"
    if citation_eval is not None:
        yield _sse("eval", citation_eval.to_dict())

    yield _sse(
        "final",
        {
            "status": overall_status,
            "answer": final_answer,
            "error": error_message,
        },
    )

    try:
        await book.write_qa_log(
            question=req.question,
            jurisdiction=ctx.jurisdiction,
            product=ctx.product,
            context_block=context_block,
            steps=step_records,
            status=overall_status,
            error=error_message,
            citation_eval=citation_eval.to_dict() if citation_eval is not None else None,
            retry_count=total_retries,
            actor=actor,
        )
        log.info(
            "audit_write",
            extra={"extra_fields": {"event": "audit_write", "entry_point": "api", "kind": "ask", "status": "saved"}},
        )
    except Exception as exc:  # audit-log failure must never break the response the user already received
        log.warning(
            "audit_write",
            extra={
                "extra_fields": {
                    "event": "audit_write",
                    "entry_point": "api",
                    "kind": "ask",
                    "status": "failed",
                    "error_type": type(exc).__name__,
                }
            },
        )

    yield _sse("done", {})


@router.post("/ask")
async def ask(
    req: AskRequest,
    request: Request,
    client: Annotated[k2.K2Client, Depends(k2_dep)],
    book: Annotated[lb.Logbook, Depends(logbook_dep)],
) -> StreamingResponse:
    if not client.enabled:
        raise HTTPException(
            status_code=503,
            detail="The advisory provider is not configured on this deployment.",
        )
    return StreamingResponse(
        _run_chain(req, client, book, request.state.principal.audit_identity()),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
