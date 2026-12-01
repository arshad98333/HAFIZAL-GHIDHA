"""Request and response models for the HTTP API."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from cold_chain.domain import catalog


class ScenarioInput(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, str_max_length=4000)

    @field_validator("product", "fault_mode", "jurisdiction", "artifact_type", check_fields=False)
    @classmethod
    def known_category(cls, value: str | None, info) -> str | None:
        if value is None:
            return value
        allowed = {
            "product": catalog.PRODUCTS,
            "fault_mode": catalog.FAULT_MODES,
            "jurisdiction": catalog.JURISDICTIONS,
            "artifact_type": catalog.ARTIFACTS,
        }
        if value not in allowed[info.field_name]:
            raise ValueError(f"Unsupported {info.field_name}")
        return value


class HealthResponse(BaseModel):
    status: str
    environment: str | None = None
    checks: list[str] = Field(default_factory=list)
    error: str | None = None


class ReadyResponse(BaseModel):
    status: str
    mongodb_db: str | None = None
    error: str | None = None


class JobStatus(StrEnum):
    pending = "pending"
    running = "running"
    succeeded = "succeeded"
    failed = "failed"
    halted = "halted"
    cancelled = "cancelled"


class JobResponse(BaseModel):
    job_id: str
    name: str
    status: JobStatus
    wave: int | None = None
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    result: dict[str, Any] | None = None
    error: str | None = None


class JobSubmitResponse(BaseModel):
    job_id: str
    name: str
    status: JobStatus
    message: str


class GenerateRequest(BaseModel):
    max_records: int | None = Field(None, ge=1, le=100_000)
    rate_per_minute: int | None = Field(None, ge=1, le=1000)


class TrainRequest(BaseModel):
    dry_run: bool = False


class GateBRequest(BaseModel):
    results_path: None = None
    notes: str | None = Field(None, max_length=4000)


class WaveAuditResponse(BaseModel):
    wave: int
    generation_log_rows: int
    kept_records: int
    gate_a_passed: bool | None = None
    gate_a_metrics: dict[str, Any] | None = None
    gate_a_failures: list[str] = Field(default_factory=list)
    export_path: str | None = None
    export_lines: int | None = None


class RecordsPage(BaseModel):
    wave: int
    total: int
    offset: int
    limit: int
    records: list[dict[str, Any]]


class RecordsCount(BaseModel):
    wave: int
    total: int
    kept: int
    by_outcome: dict[str, int]


class SimulateRequest(ScenarioInput):
    product: str = "finfish_seafood"
    fault_mode: str = "door_open"
    jurisdiction: str = "AE"
    artifact_type: str = "logger_csv"
    seed: int = 42
    is_adversarial: bool = False
    is_abstention: bool = False


class SimulateStep(BaseModel):
    id: str
    title: str
    detail: str
    status: str = "done"


class SimulateResponse(BaseModel):
    product: str
    fault_mode: str
    jurisdiction: str
    artifact_type: str
    seed: int
    readings_c: list[float]
    interval_min: int
    ambient_c: float | None
    days_since_production: int | None
    sensor_fault: bool
    peak_season: bool
    missing_fields: list[str]
    temp_band_min_c: float | None
    temp_band_max_c: float
    disposition: str
    rule_id: str
    excursion_minutes: int
    peak_temp_c: float | None
    remaining_shelf_days: int | None
    render_prompt: str
    artifact_preview: str
    guardrail_violations: list[str]
    steps: list[SimulateStep]
    spec_regime: str
    spec_clause: str


class AskRequest(ScenarioInput):
    question: str = Field(..., min_length=3, max_length=4000)
    jurisdiction: str | None = None
    product: str | None = None


class LiveOpsScenarioResponse(BaseModel):
    scenario_id: str
    source: str
    truck_id: str
    product: str
    jurisdiction: str
    fault_mode: str
    artifact_type: str
    seed: int
    readings_c: list[float]
    interval_min: int
    ambient_c: float | None
    days_since_production: int | None
    sensor_fault: bool
    peak_season: bool
    disposition: str
    rule_id: str
    excursion_minutes: int
    peak_temp_c: float | None
    remaining_shelf_days: int | None
    temp_band_min_c: float | None
    temp_band_max_c: float
    spec_regime: str
    spec_clause: str
    narrative_opening: str
    generated_at: float


class LiveOpsNarrateRequest(ScenarioInput):
    scenario_id: str
    source: str
    truck_id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9][A-Za-z0-9 _.-]*$")
    product: str
    jurisdiction: str
    fault_mode: str
    artifact_type: str
    seed: int
    readings_c: list[float] = Field(max_length=10_000)
    interval_min: int = Field(ge=1, le=1440)
    ambient_c: float | None = None
    days_since_production: int | None = Field(None, ge=0, le=36_500)
    sensor_fault: bool = False
    peak_season: bool = False
    disposition: str
    rule_id: str
    excursion_minutes: int
    peak_temp_c: float | None = None
    remaining_shelf_days: int | None = None
    temp_band_min_c: float | None = None
    temp_band_max_c: float
    spec_regime: str
    spec_clause: str
    narrative_opening: str
    generated_at: float = 0.0
    officer_note: str | None = Field(None, max_length=2000)


class DecisionTraceStepIn(BaseModel):
    model_config = ConfigDict(str_max_length=50_000)
    id: str = ""
    title: str
    output: str


class DecisionTraceExportRequest(ScenarioInput):
    """Generic payload the shared PDF template renders -- both the Ask page
    and the LiveOps page build one of these client-side from the same
    turn/narration data they already render on screen, so the exported PDF
    always matches what the officer saw."""

    kind: str = Field(..., pattern="^(ask|liveops)$")
    title: str = Field(..., min_length=1, max_length=2000)
    jurisdiction: str | None = None
    product: str | None = None
    meta_lines: list[str] = Field(default_factory=list, max_length=20)
    steps: list[DecisionTraceStepIn] = Field(max_length=10)
    final_answer: str = Field(max_length=50_000)
    citation_eval: dict[str, Any] | None = None
