"""FastAPI dependency injection helpers."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, HTTPException, Request

from cold_chain.adapters import logbook as lb
from cold_chain.adapters.azure_advisory import AzureAdvisoryClient
from cold_chain.api.jobs import Job, job_manager
from cold_chain.api.security import authenticate
from cold_chain.config import RuntimeSettings as Settings
from cold_chain.config import get_runtime_settings as get_settings


def settings_dep() -> Settings:
    try:
        return get_settings()
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Service configuration is unavailable.") from exc


async def logbook_dep(
    request: Request,
    settings: Annotated[Settings, Depends(settings_dep)],
) -> AsyncIterator[lb.Logbook]:
    async with request.app.state.storage_lock:
        if not getattr(request.app.state, "logbook", None):
            book = lb.Logbook(settings, "api")
            try:
                await book.__aenter__()
            except Exception as exc:
                raise HTTPException(503, "Storage is temporarily unavailable.") from exc
            request.app.state.logbook = book
    yield request.app.state.logbook


async def advisory_dep(
    settings: Annotated[Settings, Depends(settings_dep)],
    request: Request,
) -> AzureAdvisoryClient:
    if not getattr(request.app.state, "azure_advisory", None):
        request.app.state.azure_advisory = AzureAdvisoryClient(settings)
    return request.app.state.azure_advisory


async def demo_logbook_dep(request: Request, principal=Depends(authenticate)):
    if principal.actor_type != "demo":
        yield None
        return
    async for book in logbook_dep(request, settings_dep()):
        yield book


def job_dep(job_id: str) -> Job:
    job = job_manager.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"job not found: {job_id}")
    return job
