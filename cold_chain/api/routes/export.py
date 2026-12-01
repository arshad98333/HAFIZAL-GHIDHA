"""Branded PDF export -- ``POST /export/decision-trace.pdf``.

One endpoint shared by the Ask page and the LiveOps page: both post the
same generic ``DecisionTraceExportRequest`` shape (title, optional
jurisdiction/product, free-form meta lines, the reasoning steps already
shown on screen, the final answer, and the citation-fidelity eval), and get
back the same branded, uniformly-formatted PDF regardless of which feature
produced it. See ``cold_chain/api/pdf_export.py`` for the template itself
and why it is intentionally one shared function, not two.

No model call happens here. Demo callers use MongoDB only for the shared quota.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from starlette.concurrency import run_in_threadpool
from starlette.responses import Response

from cold_chain.api import demo
from cold_chain.api.deps import demo_logbook_dep
from cold_chain.api.pdf_export import DecisionStep, DecisionTraceDocument, render_decision_trace_pdf
from cold_chain.api.schemas import DecisionTraceExportRequest
from cold_chain.api.security import _admit_paid_request
from cold_chain.domain import compliance_qa as qa

router = APIRouter(prefix="/export", tags=["export"])


@router.post("/decision-trace.pdf")
async def export_decision_trace_pdf(
    req: DecisionTraceExportRequest, request: Request, book=Depends(demo_logbook_dep)
) -> Response:
    await demo.admit(request, book)
    _admit_paid_request(request)
    doc = DecisionTraceDocument(
        kind=req.kind,
        title=req.title,
        jurisdiction=req.jurisdiction,
        product=req.product,
        meta_lines=["Client-supplied advisory report; not an authenticated decision record.", *req.meta_lines],
        steps=[DecisionStep(title=s.title, output=s.output) for s in req.steps],
        final_answer=req.final_answer,
        citation_eval=qa.evaluate_citations(
            req.final_answer, qa.production_context(req.title, jurisdiction=req.jurisdiction, product=req.product)
        ).to_dict(),
    )
    pdf_bytes = await run_in_threadpool(render_decision_trace_pdf, doc)
    filename = f"gcc-coldchain-{req.kind}-decision-trace.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
