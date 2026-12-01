"""Generate synthetic truck scenarios and stream an advisory explanation.

Narration accepts the scenario posted by the client. Completed narrations
are recorded in qa_log with kind="liveops"."""

from __future__ import annotations

import json
import time
from collections.abc import AsyncIterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request
from starlette.responses import StreamingResponse

from cold_chain.adapters import logbook as lb
from cold_chain.adapters.azure_advisory import AdvisoryError, AzureAdvisoryClient
from cold_chain.adapters.routed_advisory import routed_stream
from cold_chain.api.deps import advisory_dep, logbook_dep
from cold_chain.api.schemas import LiveOpsNarrateRequest, LiveOpsScenarioResponse
from cold_chain.api.security import admit_ai_request, require_narration
from cold_chain.domain import compliance_qa as qa
from cold_chain.domain import liveops as lo
from cold_chain.domain import model_router
from cold_chain.domain.rules_engine import SPECS, WorldState, label
from cold_chain.observability.telemetry import get_logger

log = get_logger(__name__)

router = APIRouter(prefix="/liveops", tags=["liveops"])


def _sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _scenario_from_request(req: LiveOpsNarrateRequest) -> lo.TruckScenario:
    state = WorldState(
        product=req.product,
        readings_c=req.readings_c,
        interval_min=req.interval_min,
        ambient_c=req.ambient_c,
        days_since_production=req.days_since_production,
        sensor_fault=req.sensor_fault,
        peak_season=req.peak_season,
    )
    decision = label(state)
    spec = SPECS[state.product]
    return lo.TruckScenario(
        scenario_id=req.scenario_id,
        source="client_supplied",
        truck_id=req.truck_id,
        product=req.product,
        jurisdiction=req.jurisdiction,
        fault_mode=req.fault_mode,
        artifact_type=req.artifact_type,
        seed=req.seed,
        readings_c=req.readings_c,
        interval_min=req.interval_min,
        ambient_c=req.ambient_c,
        days_since_production=req.days_since_production,
        sensor_fault=req.sensor_fault,
        peak_season=req.peak_season,
        disposition=decision.disposition,
        rule_id=decision.rule_id,
        excursion_minutes=decision.excursion_minutes,
        peak_temp_c=decision.peak_temp_c,
        remaining_shelf_days=decision.remaining_shelf_days,
        temp_band_min_c=spec.temp_min_c,
        temp_band_max_c=spec.temp_max_c,
        spec_regime=spec.regime,
        spec_clause=spec.clause,
        narrative_opening="Scenario recomputed from client-supplied observations; telemetry provenance is unverified.",
        generated_at=req.generated_at,
    )


@router.post("/scenario", response_model=LiveOpsScenarioResponse)
def scenario() -> LiveOpsScenarioResponse:
    """A brand-new random truck scenario -- deterministic physics + rules
    engine, same pipeline the Simulation page uses, just randomized."""
    s = lo.generate_random_scenario()
    return LiveOpsScenarioResponse(**s.to_dict())


async def _run_narration(
    req: LiveOpsNarrateRequest,
    client: AzureAdvisoryClient,
    book: lb.Logbook,
    actor: dict[str, str] | None = None,
) -> AsyncIterator[str]:
    scenario_obj = _scenario_from_request(req)
    question_text = lo.scenario_question_text(scenario_obj, req.officer_note)
    retrieval_started = time.perf_counter()
    ctx = qa.production_context(question_text, jurisdiction=scenario_obj.jurisdiction, product=scenario_obj.product)
    context_block = qa.format_context_block(ctx)
    log.info(
        "retrieval_completed",
        extra={
            "extra_fields": {
                "event": "retrieval_completed",
                "entry_point": "api",
                "kind": "liveops",
                "duration_s": round(time.perf_counter() - retrieval_started, 6),
                "rule_count": len(ctx.rules),
                "rule_ids": [rule["rule_id"] for rule in ctx.rules],
                "has_citation": ctx.citation is not None,
                "product_mismatch": ctx.product_mismatch,
            }
        },
    )

    decision = model_router.route(
        question_text,
        ctx,
        fast_model=getattr(client, "model_name", "scripted"),
        strong_model=getattr(client, "strong_model_name", None),
        disposition=scenario_obj.disposition,
    )
    log.info(
        "model_routed",
        extra={
            "extra_fields": {"event": "model_routed", "entry_point": "api", "kind": "liveops", **decision.to_dict()}
        },
    )

    yield _sse(
        "context",
        {
            "route": decision.to_dict(),
            "scenario_id": scenario_obj.scenario_id,
            "jurisdiction": ctx.jurisdiction,
            "product": ctx.product,
            "matched_rule_ids": [r["rule_id"] for r in ctx.rules],
            "has_citation": ctx.citation is not None,
        },
    )

    step_records: list[dict[str, Any]] = []
    prior_outputs: dict[str, str] = {}
    overall_status = "succeeded"
    error_message: str | None = None
    total_retries = 0

    for step_id, title in lo.LIVEOPS_STEPS:
        yield _sse("step_start", {"id": step_id, "title": title})
        messages = lo.build_narration_messages(
            step_id,
            scenario=scenario_obj,
            context_block=context_block,
            officer_note=req.officer_note,
            prior_outputs=prior_outputs,
        )
        parts: list[str] = []
        routes: list[dict[str, Any]] = []
        preview_seen = False
        try:
            async for event in routed_stream(
                client,
                messages,
                decision,
                accept=lambda text: qa.evaluate_citations(text, ctx).all_verified,
                stream_preview=True,
            ):
                if event["type"] == "route":
                    routes.append({k: v for k, v in event.items() if k != "type"})
                    yield _sse("route", {"id": step_id, **routes[-1]})
                    if event["stage"] != "initial":
                        preview_seen = False
                        yield _sse("step_start", {"id": step_id, "title": title})
                elif event["type"] == "preview":
                    preview_seen = True
                    yield _sse("step_delta", {"id": step_id, "delta": event["text"]})
                elif event["type"] == "rate_limited":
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
                    if not preview_seen:
                        yield _sse("step_delta", {"id": step_id, "delta": event["text"]})
        except AdvisoryError as exc:
            error_message = str(exc)
            overall_status = "failed"
            yield _sse("step_error", {"id": step_id, "title": title, "error": error_message})
            step_records.append(
                {"id": step_id, "title": title, "output": "".join(parts), "error": error_message, "routes": routes}
            )
            break

        output = "".join(parts)
        prior_outputs[step_id] = output
        step_records.append({"id": step_id, "title": title, "output": output, "error": None, "routes": routes})
        yield _sse("step_done", {"id": step_id, "title": title, "output": output})

    final_answer = prior_outputs.get(lo.STEP_GSO_SOLUTION, "")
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
            question=question_text,
            jurisdiction=ctx.jurisdiction,
            product=ctx.product,
            context_block=context_block,
            steps=step_records,
            status=overall_status,
            error=error_message,
            citation_eval=citation_eval.to_dict() if citation_eval is not None else None,
            retry_count=total_retries,
            kind="liveops",
            scenario=scenario_obj.to_dict(),
            actor=actor,
        )
        log.info(
            "audit_write",
            extra={
                "extra_fields": {"event": "audit_write", "entry_point": "api", "kind": "liveops", "status": "saved"}
            },
        )
    except Exception as exc:  # audit-log failure must never break the response already sent
        log.warning(
            "audit_write",
            extra={
                "extra_fields": {
                    "event": "audit_write",
                    "entry_point": "api",
                    "kind": "liveops",
                    "status": "failed",
                    "error_type": type(exc).__name__,
                }
            },
        )

    yield _sse("done", {})


@router.post("/narrate", dependencies=[Depends(require_narration)])
async def narrate(
    req: LiveOpsNarrateRequest,
    request: Request,
    client: Annotated[AzureAdvisoryClient, Depends(advisory_dep)],
    book: Annotated[lb.Logbook, Depends(logbook_dep)],
) -> StreamingResponse:
    if not client.enabled:
        raise HTTPException(
            status_code=503,
            detail="The advisory provider is not configured on this deployment.",
        )
    await admit_ai_request(request, book)
    return StreamingResponse(
        _run_narration(req, client, book, request.state.principal.audit_identity()),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
