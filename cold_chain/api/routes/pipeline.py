"""Development-only pipeline stage endpoints."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Response

from cold_chain.api import pipeline
from cold_chain.api.jobs import job_manager
from cold_chain.api.schemas import GateBRequest, GenerateRequest, JobStatus, JobSubmitResponse, TrainRequest

router = APIRouter(prefix="/waves", tags=["pipeline"])


async def _execute(
    name: str, wave: int, factory: Callable[[], Awaitable[dict[str, Any]]], background: bool, response: Response
) -> JobSubmitResponse | dict:
    job = await job_manager.submit(name, factory, wave=wave)
    if background:
        response.status_code = 202
        return JobSubmitResponse(
            job_id=job.job_id, name=job.name, status=job.status, message=f"Poll GET /jobs/{job.job_id} for status."
        )
    await job._task
    if job.status == JobStatus.failed:
        raise HTTPException(500, "Pipeline stage failed; check operator logs.")
    return job.result or {}


@router.post("/{wave}/plan")
async def post_plan(wave: int, response: Response, background: bool = Query(True)) -> JobSubmitResponse | dict:
    return await _execute("plan", wave, lambda: pipeline.run_plan(wave), background, response)


@router.post("/{wave}/generate")
async def post_generate(
    wave: int, response: Response, body: GenerateRequest | None = None, background: bool = Query(True)
) -> JobSubmitResponse | dict:
    body = body or GenerateRequest()
    return await _execute(
        "generate",
        wave,
        lambda: pipeline.run_generate(wave, max_records=body.max_records, rate_per_minute=body.rate_per_minute),
        background,
        response,
    )


@router.post("/{wave}/gate-a")
async def post_gate_a(wave: int, response: Response, background: bool = Query(True)) -> JobSubmitResponse | dict:
    return await _execute("gate-a", wave, lambda: pipeline.run_gate_a(wave), background, response)


@router.post("/{wave}/preflight")
async def post_preflight(wave: int, response: Response, background: bool = Query(False)) -> JobSubmitResponse | dict:
    return await _execute("preflight", wave, lambda: pipeline.run_preflight(wave), background, response)


@router.post("/{wave}/train")
async def post_train(
    wave: int, response: Response, body: TrainRequest | None = None, background: bool = Query(True)
) -> JobSubmitResponse | dict:
    body = body or TrainRequest()
    return await _execute("train", wave, lambda: pipeline.run_train(wave, dry_run=body.dry_run), background, response)


@router.post("/{wave}/gate-b")
async def post_gate_b(
    wave: int, response: Response, body: GateBRequest | None = None, background: bool = Query(True)
) -> JobSubmitResponse | dict:
    body = body or GateBRequest()
    return await _execute("gate-b", wave, lambda: pipeline.run_gate_b(wave, notes=body.notes), background, response)
