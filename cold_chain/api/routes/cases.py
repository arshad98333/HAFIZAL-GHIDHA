"""Cases, review queue and resumable checkpoint events."""

import asyncio
import json
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from starlette.responses import Response, StreamingResponse

from cold_chain.adapters.case_store import CaseConflict, CaseStore
from cold_chain.api import demo
from cold_chain.api.auth0 import Principal
from cold_chain.api.case_service import advance
from cold_chain.api.deps import advisory_dep, logbook_dep
from cold_chain.api.pdf_export import DecisionStep, DecisionTraceDocument, render_decision_trace_pdf
from cold_chain.api.security import _admit_paid_request, admit_ai_request, authenticate
from cold_chain.domain.cases import CaseAction, CaseInput, human_action, new_case
from cold_chain.observability.telemetry import get_logger

log = get_logger(__name__)

router = APIRouter(tags=["cases"])
Caller = Annotated[Principal, Depends(authenticate)]


def store_dep(book=Depends(logbook_dep)):
    return CaseStore(book.db)


Store = Annotated[CaseStore, Depends(store_dep)]


def permission(principal, name, *, human=False):
    if human and principal.actor_type != "user":
        raise HTTPException(403, "A named human account is required for this action.")
    if name not in principal.permissions and not (
        not human and principal.actor_type == "legacy" and "*" in principal.permissions
    ):
        raise HTTPException(403, "Your account does not have permission for this action.")


async def owned_case(store, case_id, principal):
    case = await store.get(case_id)
    if not case:
        raise HTTPException(404, "Case not found.")
    if case["owner"] != principal.subject and not principal.permissions.intersection(
        {"read:operations", "approve:cases", "signoff:cases"}
    ):
        raise HTTPException(404, "Case not found.")
    return case


def public_case(case):
    return {key: value for key, value in case.items() if key not in {"lease", "lease_until", "_id"}}


@router.post("/cases", status_code=201)
async def create_case(
    body: CaseInput,
    request: Request,
    principal: Caller,
    store: Store,
    client=Depends(advisory_dep),
    book=Depends(logbook_dep),
):
    permission(principal, "ask:compliance")
    await admit_ai_request(request, book, reservation=25000)
    case = new_case(body, principal.subject)
    await store.create(case)
    return public_case(await advance(store, client, case["id"]))


@router.get("/cases")
async def list_cases(principal: Caller, store: Store):
    return await store.queue(owner=principal.subject)


@router.get("/review-queue")
async def review_queue(principal: Caller, store: Store):
    permission(principal, "approve:cases", human=True)
    advice = (
        await store.db.qa_log.find({"status": "needs_review"}, {"question": 1, "ts": 1, "kind": 1, "status": 1})
        .sort("ts", -1)
        .limit(50)
        .to_list(length=50)
    )
    for item in advice:
        item["id"] = str(item.pop("_id"))
    return {"cases": await store.queue(), "advice": advice}


@router.get("/cases/{case_id}")
async def get_case(case_id: str, principal: Caller, store: Store):
    return public_case(await owned_case(store, case_id, principal))


@router.post("/cases/{case_id}/resume")
async def resume_case(
    case_id: str,
    request: Request,
    principal: Caller,
    store: Store,
    client=Depends(advisory_dep),
    book=Depends(logbook_dep),
):
    await owned_case(store, case_id, principal)
    permission(principal, "ask:compliance")
    await demo.admit(request, book)
    _admit_paid_request(request)
    try:
        return public_case(await advance(store, client, case_id))
    except CaseConflict as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post("/cases/{case_id}/{action}")
async def act(
    case_id: str, action: str, body: CaseAction, principal: Caller, store: Store, client=Depends(advisory_dep)
):
    case = await owned_case(store, case_id, principal)
    if action in {"confirm-evidence", "answer"}:
        if case["owner"] != principal.subject or principal.actor_type != "user":
            raise HTTPException(403, "The named case owner must confirm the evidence.")
    elif action in {"approve", "return", "override", "signoff"}:
        permission(principal, "signoff:cases" if action == "signoff" else "approve:cases", human=True)
    else:
        raise HTTPException(404, "Action not found.")
    try:
        opened_at = case["events"][-1]["at"] if case["events"] else case["created_at"]
        waited_s = max(0, (datetime.now(UTC) - datetime.fromisoformat(opened_at)).total_seconds())
        checkpoint = case.get("checkpoint")
        human_action(case, action, principal.subject, body)
        await store.save(case)
        log.info(
            "case_human_action",
            extra={
                "extra_fields": {
                    "event": "case_human_action",
                    "case_id": case_id,
                    "action": action,
                    "checkpoint": checkpoint,
                    "wait_seconds": round(waited_s, 3),
                    "stage": case["stage"],
                }
            },
        )
        if action in {"confirm-evidence", "answer"}:
            case = await advance(store, client, case_id)
        return public_case(case)
    except CaseConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get("/cases/{case_id}/report.pdf")
async def case_report(case_id: str, principal: Caller, store: Store):
    permission(principal, "export:reports")
    case = await owned_case(store, case_id, principal)
    if case["stage"] != "approved" or not case["final"]:
        raise HTTPException(409, "Complete the required human approvals before exporting a final record.")
    final = case["final"]
    document = DecisionTraceDocument(
        kind="case",
        title=f"Case {case_id}",
        jurisdiction=case["evidence"]["jurisdiction"],
        product=case["evidence"]["product"],
        meta_lines=[
            f"Recorded human decision: {final['decision']}",
            f"Rule assessment: {case['assessment']['disposition']}",
            f"Automated verification flags: {(case.get('verification') or {}).get('issues', [])}",
            f"Reviewer: {final['actor']}",
            f"Recorded at: {final['at']}",
            "Advisory record; not a shipment release authorization or a digital signature.",
        ],
        steps=[
            DecisionStep(title=action["action"], output=f"{action['actor']} / {action['at']}\n{action['reason']}")
            for action in case["human_actions"]
        ],
        final_answer=case["draft"]["en"],
        citation_eval=None,
    )
    return Response(
        render_decision_trace_pdf(document),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="case-{case_id}.pdf"'},
    )


@router.get("/cases/{case_id}/events")
async def case_events(case_id: str, request: Request, principal: Caller, store: Store):
    await owned_case(store, case_id, principal)
    try:
        cursor = max(0, int(request.headers.get("Last-Event-ID", "0")))
    except ValueError as exc:
        raise HTTPException(400, "Invalid event cursor.") from exc

    async def events():
        nonlocal cursor
        for _ in range(12):
            if await request.is_disconnected():
                return
            case = await owned_case(store, case_id, principal)
            for index, event in enumerate(case["events"], 1):
                if index > cursor:
                    yield f"id: {index}\nevent: checkpoint\ndata: {json.dumps(jsonable_encoder(event), ensure_ascii=False)}\n\n"
                    cursor = index
            if case["stage"] in {"approved", "returned"}:
                yield "event: done\ndata: {}\n\n"
                return
            yield ": keep-alive\n\n"
            await asyncio.sleep(5)

    return StreamingResponse(
        events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    )
