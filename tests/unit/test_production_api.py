"""Regression coverage for API execution and decision integrity."""

from __future__ import annotations

import asyncio
from contextlib import suppress
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi.testclient import TestClient

from cold_chain.api import pipeline
from cold_chain.api.app import create_app
from cold_chain.api.jobs import JobManager
from cold_chain.api.routes import pipeline as pipeline_routes
from cold_chain.api.routes.liveops import _scenario_from_request
from cold_chain.api.schemas import LiveOpsNarrateRequest
from cold_chain.config import Settings
from cold_chain.domain import compliance_qa as qa
from cold_chain.domain.rules_engine import SPECS, WorldState, label


async def test_sink_cleanup_preserves_successful_stage_result(env_settings, monkeypatch):
    settings = Settings(_env_file=None)
    book = AsyncMock()
    book.__aenter__.return_value = book
    monkeypatch.setattr(pipeline.lb, "Logbook", lambda *_: book)
    monkeypatch.setattr(pipeline, "configure_logging", lambda *_: None)
    sink = asyncio.create_task(asyncio.Event().wait())
    monkeypatch.setattr(pipeline, "attach_mongo_sink", lambda *args, **kwargs: sink)

    result = await pipeline._with_sink(settings, 1, AsyncMock(return_value={"wave": 1, "ready": True}))

    assert result == {"wave": 1, "ready": True}
    assert sink.cancelled()


async def test_halted_pipeline_job_is_not_reported_as_successful():
    manager = JobManager()
    job = await manager.submit(
        "train", AsyncMock(return_value={"halted": True, "reason": "Gate A has not passed"}), wave=1
    )
    await job._task

    assert job.status in {"failed", "halted"}
    assert job.error == "Gate A has not passed"
    assert job.finished_at is not None


async def test_cancelling_running_job_records_terminal_status():
    started = asyncio.Event()

    async def stage():
        started.set()
        await asyncio.Event().wait()
        return {}

    manager = JobManager()
    job = await manager.submit("generate", stage, wave=1)
    await started.wait()
    job._task.cancel()
    with suppress(asyncio.CancelledError):
        await job._task

    assert job.status == "cancelled"
    assert job.finished_at is not None


async def test_cancel_before_stage_starts_allows_next_job():
    manager = JobManager()
    job = await manager.submit("generate", AsyncMock(return_value={"kept": 1}), wave=1)
    job._task.cancel()
    await asyncio.gather(job._task, return_exceptions=True)

    assert job.status == "cancelled"
    assert job.finished_at is not None
    next_job = await manager.submit("generate", AsyncMock(return_value={"kept": 2}), wave=1)
    await next_job._task
    assert next_job.status == "succeeded"


@pytest.mark.parametrize("background", [True, False])
async def test_inline_stage_cannot_overlap_active_pipeline_stage(env_settings, monkeypatch, background):
    monkeypatch.setenv("ENABLE_PIPELINE_API", "true")
    monkeypatch.setenv("ENVIRONMENT", "development")
    token = "test-admin-token-for-production-api-regressions"
    monkeypatch.setenv("API_ADMIN_TOKEN", token)
    manager = JobManager()
    monkeypatch.setattr(pipeline_routes, "job_manager", manager)
    started = asyncio.Event()
    release = asyncio.Event()

    async def generate(*args, **kwargs):
        started.set()
        await release.wait()
        return {"kept": 1}

    monkeypatch.setattr(pipeline, "run_generate", generate)
    monkeypatch.setattr(pipeline, "run_preflight", AsyncMock(return_value={"ready": True}))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app()),
        base_url="http://test",
        headers={"Authorization": f"Bearer {token}"},
    ) as client:
        first = asyncio.create_task(client.post(f"/waves/1/generate?background={str(background).lower()}"))
        try:
            await asyncio.wait_for(started.wait(), timeout=5)
            second = await client.post("/waves/1/preflight")
            assert second.status_code == 409
        finally:
            release.set()
            await first
            await asyncio.gather(*(job._task for job in manager.list_jobs()))


def test_default_inline_preflight_returns_stage_payload(env_settings, monkeypatch):
    monkeypatch.setenv("ENABLE_PIPELINE_API", "true")
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("API_ADMIN_TOKEN", "test-admin-token-for-production-api-regressions")
    monkeypatch.setattr(pipeline, "get_settings", lambda: Settings(_env_file=None))
    payload = {"wave": 1, "ready": False, "checks": {"export_exists": {"ok": False}}}
    monkeypatch.setattr(pipeline, "run_preflight", AsyncMock(return_value=payload))
    client = TestClient(create_app(), raise_server_exceptions=False)

    response = client.post(
        "/waves/1/preflight",
        headers={"Authorization": "Bearer test-admin-token-for-production-api-regressions"},
    )

    assert response.status_code == 200
    assert response.json() == payload


@pytest.mark.parametrize(
    "field",
    [
        "disposition",
        "rule_id",
        "excursion_minutes",
        "peak_temp_c",
        "remaining_shelf_days",
        "temp_band_min_c",
        "temp_band_max_c",
        "spec_regime",
        "spec_clause",
    ],
)
def test_liveops_recomputes_decisions_and_metrics_from_readings(field):
    state = WorldState("finfish_seafood", [12.0] * 48, 5, days_since_production=1)
    expected_label = label(state)
    spec = SPECS[state.product]
    request = LiveOpsNarrateRequest(
        scenario_id="tampered",
        source="synthetic_random",
        truck_id="REEFER-AE-1234",
        product=state.product,
        jurisdiction="AE",
        fault_mode="compressor_fail",
        artifact_type="logger_csv",
        seed=42,
        readings_c=state.readings_c,
        interval_min=state.interval_min,
        days_since_production=state.days_since_production,
        disposition="accept",
        rule_id="R999_forged",
        excursion_minutes=0,
        peak_temp_c=2.0,
        remaining_shelf_days=100,
        temp_band_min_c=-100.0,
        temp_band_max_c=100.0,
        spec_regime="ambient",
        spec_clause="forged exemption",
        narrative_opening="Safe for release.",
    )
    expected = {
        "disposition": expected_label.disposition,
        "rule_id": expected_label.rule_id,
        "excursion_minutes": expected_label.excursion_minutes,
        "peak_temp_c": expected_label.peak_temp_c,
        "remaining_shelf_days": expected_label.remaining_shelf_days,
        "temp_band_min_c": spec.temp_min_c,
        "temp_band_max_c": spec.temp_max_c,
        "spec_regime": spec.regime,
        "spec_clause": spec.clause,
    }

    scenario = _scenario_from_request(request)

    assert getattr(scenario, field) == expected[field]


def test_answer_without_citations_is_not_verified():
    context = qa.retrieve("Chilled fish transport", jurisdiction="AE", product="finfish_seafood")

    result = qa.evaluate_citations("Release the shipment.", context)

    assert result.all_verified is False


def test_citation_metadata_distinguishes_identifier_checks_from_claim_verification():
    context = qa.retrieve("Chilled fish transport", jurisdiction="AE", product="finfish_seafood")

    result = qa.evaluate_citations("GSO 150-1 allows fish transport at 50 degrees Celsius.", context).to_dict()

    assert result["verification_scope"] == "identifier_membership_only"
    assert result["claims_verified"] is False
