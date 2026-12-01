"""Case contracts and human checkpoints. Only code can set the assessment."""

from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator

from cold_chain.domain.catalog import JURISDICTIONS, PRODUCTS
from cold_chain.domain.rules_engine import WorldState, label


class CaseInput(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    @field_validator("product", "jurisdiction")
    @classmethod
    def known_category(cls, value, info):
        if value not in (PRODUCTS if info.field_name == "product" else JURISDICTIONS):
            raise ValueError(f"Unsupported {info.field_name}")
        return value

    product: str
    jurisdiction: str
    language: Literal["en", "ar"] = "en"
    readings_c: list[float] = Field(default_factory=list, max_length=2000)
    interval_min: int | None = Field(None, ge=1, le=1440)
    days_since_production: int | None = Field(None, ge=0, le=36500)
    ambient_c: float | None = Field(None, ge=-100, le=100)
    sensor_fault: bool = False
    source_kind: Literal["structured", "logger_csv", "chat_message", "qc_form_ocr", "voice_note"] = "structured"
    source_text: str = Field("", max_length=12000)


class CaseAction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=1)
    reason: str = Field("", max_length=2000)
    evidence: CaseInput | None = None
    decision: Literal["accept", "hold_for_qa", "reject", "insufficient_data"] | None = None


WAIT_STAGES = {
    "confirm_evidence": ("H1", 4),
    "awaiting_evidence": ("H2", 24),
    "awaiting_approval": ("H3", 24),
    "awaiting_second_signoff": ("H4", 8),
}


def now() -> str:
    return datetime.now(UTC).isoformat()


def new_case(evidence: CaseInput, actor: str) -> dict:
    return {
        "id": str(uuid4()),
        "version": 1,
        "owner": actor,
        "stage": "created",
        "created_at": now(),
        "evidence": evidence.model_dump(),
        "assessment": None,
        "confidence": None,
        "agent_runs": [],
        "questions": [],
        "human_actions": [],
        "events": [],
        "draft": None,
        "verification": None,
        "final": None,
        "tokens": 0,
        "reserved_tokens": 0,
        "machine_seconds": 0.0,
        "rounds": 0,
        "escalation": None,
    }


def transition(case: dict, stage: str, reason: str = "") -> None:
    before = case["stage"]
    case["stage"] = stage
    case["updated_at"] = now()
    case["events"].append({"stage": stage, "previous": before, "at": now(), "reason": reason})
    case["due_at"] = None
    if stage in WAIT_STAGES:
        checkpoint, hours = WAIT_STAGES[stage]
        case["checkpoint"] = checkpoint
        case["due_at"] = (datetime.now(UTC) + timedelta(hours=hours)).isoformat()
    else:
        case["checkpoint"] = None


def missing_evidence(evidence: dict) -> list[str]:
    return [
        field
        for field in ("readings_c", "interval_min", "days_since_production")
        if evidence.get(field) is None or evidence.get(field) == []
    ]


def assess(evidence: dict) -> dict:
    return asdict(
        label(
            WorldState(
                product=evidence["product"],
                readings_c=evidence["readings_c"],
                interval_min=evidence["interval_min"] or 1,
                ambient_c=evidence["ambient_c"],
                days_since_production=evidence["days_since_production"],
                sensor_fault=evidence["sensor_fault"],
                missing_fields=tuple(missing_evidence(evidence)),
            )
        )
    )


def human_action(case: dict, action: str, actor: str, payload: CaseAction) -> None:
    """Authorization is enforced at the HTTP boundary; stage and sign-off integrity live here."""
    if payload.version != case["version"]:
        raise ValueError("This case changed. Refresh before continuing.")
    if action in {"return", "override", "signoff"} and not payload.reason.strip():
        raise ValueError("A reason is required.")
    before = {"stage": case["stage"], "evidence": case["evidence"], "final": case["final"]}
    stage = case["stage"]
    if action in {"confirm-evidence", "answer"}:
        expected = "confirm_evidence" if action == "confirm-evidence" else "awaiting_evidence"
        if stage != expected:
            raise ValueError("This checkpoint is not open.")
        if payload.evidence:
            if (payload.evidence.product, payload.evidence.jurisdiction) != (
                case["evidence"]["product"],
                case["evidence"]["jurisdiction"],
            ):
                raise ValueError("Create a new case to change the product or jurisdiction.")
            case["evidence"] = payload.evidence.model_dump()
        elif action == "answer" and not payload.reason.strip():
            raise ValueError("Provide evidence or explain why it is unavailable.")
        case["evidence_confirmed"] = True
        case["evidence_unavailable"] = action == "answer" and bool(missing_evidence(case["evidence"]))
        transition(case, "assessing", payload.reason)
    elif action == "return" and stage in {"awaiting_approval", "awaiting_second_signoff"}:
        transition(case, "returned", payload.reason)
    elif action in {"approve", "override"} and stage == "awaiting_approval":
        if not case["assessment"] or not case["draft"]:
            raise ValueError("An assessment and reviewed draft are required.")
        if action == "override" and payload.decision is None:
            raise ValueError("Choose a decision for the override.")
        decision = payload.decision if action == "override" else case["assessment"]["disposition"]
        case["first_approval"] = {"actor": actor, "at": now(), "decision": decision, "reason": payload.reason}
        needs_second = action == "override" or case["assessment"]["disposition"] != "accept" or case.get("escalation")
        if needs_second:
            transition(case, "awaiting_second_signoff")
        else:
            case["final"] = {**case["first_approval"], "advisory_only": True}
            transition(case, "approved")
    elif action == "signoff" and stage == "awaiting_second_signoff":
        first = case.get("first_approval")
        if not first or first["actor"] == actor:
            raise ValueError("A different senior QA reviewer must provide the second sign-off.")
        case["final"] = {
            "actor": actor,
            "first_approver": first["actor"],
            "at": now(),
            "decision": payload.decision or first["decision"],
            "reason": payload.reason,
            "advisory_only": True,
        }
        transition(case, "approved")
    else:
        raise ValueError("This action is not available at the current stage.")
    case["human_actions"].append(
        {
            "action": action,
            "actor": actor,
            "at": now(),
            "reason": payload.reason,
            "before": before,
            "after": {"stage": case["stage"], "evidence": case["evidence"], "final": case["final"]},
        }
    )
