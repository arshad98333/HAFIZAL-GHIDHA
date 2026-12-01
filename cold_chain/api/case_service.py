"""Persisted code supervisor. Human waits hold no task, connection or model call."""

import asyncio
import json
import math
import re
import time

from cold_chain.adapters.case_agents import CaseAgents, CaseLimit
from cold_chain.domain.case_tools import tool
from cold_chain.domain.cases import CaseInput, assess, missing_evidence, transition
from cold_chain.observability.telemetry import get_logger

log = get_logger(__name__)
MACHINE_STAGES = {"created", "intake", "assessing", "researching", "drafting", "verifying"}
QUESTIONS = {
    "readings_c": (
        "Provide the individual temperature readings, or explain why the log is unavailable.",
        "قدم قراءات درجة الحرارة الفردية، أو وضح سبب عدم توفر السجل.",
    ),
    "interval_min": ("How many minutes separate consecutive readings?", "كم دقيقة تفصل بين القراءات المتتالية؟"),
    "days_since_production": ("How many days have passed since production?", "كم يوماً مضى منذ الإنتاج؟"),
}


def verify_draft(draft, rules):
    """Necessary checks, supplemented by a semantic judge and a mandatory human review."""
    if not isinstance(draft, dict) or not all(isinstance(draft.get(k), str) and draft[k].strip() for k in ("en", "ar")):
        return ["A bilingual draft is required."]
    sources = {rule["rule_id"]: json.dumps(rule, ensure_ascii=False) for rule in rules}
    claims = draft.get("claims")
    issues = []
    if not isinstance(claims, list) or not claims:
        return ["The draft does not identify its supporting claims."]
    for claim in claims:
        if (
            not isinstance(claim, dict)
            or claim.get("rule_id") not in sources
            or not isinstance(claim.get("quote"), str)
            or not claim["quote"]
            or claim["quote"] not in sources[claim["rule_id"]]
        ):
            issues.append("A claim lacks an exact quote from a supplied rule.")
    text = draft["en"] + "\n" + draft["ar"]
    if re.search(
        r"(?:approved for release|release (?:the|this) shipment|يمكن الإفراج|تمت الموافقة على الإفراج)", text, re.I
    ):
        issues.append("The draft contains a release instruction.")
    return issues


async def advance(store, client, case_id):
    case = await store.acquire(case_id)
    started = time.perf_counter()
    agents = CaseAgents(client, store, case)
    try:
        if case["stage"] not in MACHINE_STAGES:
            return case
        remaining = 60 - case["machine_seconds"]
        if remaining <= 0:
            raise CaseLimit("Machine time limit reached; human review required.")
        async with asyncio.timeout(remaining):
            while case["stage"] in MACHINE_STAGES:
                stage, evidence = case["stage"], case["evidence"]
                if stage == "created":
                    transition(case, "intake")
                elif stage == "intake":
                    if evidence["source_text"] and evidence["source_kind"] != "structured":
                        parsed = await agents.run("intake", {"evidence": evidence})
                        fields = {
                            key: parsed[key]
                            for key in ("readings_c", "interval_min", "days_since_production")
                            if key in parsed
                        }
                        case["evidence"] = CaseInput(**{**evidence, **fields}).model_dump()
                        # Model confidence alone cannot authenticate a field extraction.
                        confidence = float(parsed.get("confidence", 0))
                        if not math.isfinite(confidence) or not 0 <= confidence <= 1:
                            raise ValueError("Invalid extraction confidence.")
                        case["confidence"] = min(confidence, 0.79)
                        case["intake_conflict"] = bool(parsed.get("conflict", False))
                        transition(case, "confirm_evidence", "Confirm extracted values against the original evidence.")
                    else:
                        case["confidence"] = 1.0
                        transition(case, "assessing")
                elif stage == "assessing":
                    case["assessment"] = tool("assessment", "run_rules", case_id=case_id, evidence=evidence)
                    transition(case, "researching")
                elif stage == "researching":
                    rules = tool("regulation", "get_rules", case_id=case_id, evidence=evidence)
                    missing = tool("evidence_gap", "list_required_evidence", case_id=case_id, evidence=evidence)
                    # Both workers read the same persisted evidence. Neither can change it.
                    results = await asyncio.gather(
                        agents.run(
                            "regulation",
                            {
                                "assessment": case["assessment"],
                                "product": evidence["product"],
                                "rules": [
                                    {
                                        "rule_id": r["rule_id"],
                                        "title": r.get("title"),
                                        "agent_must": r.get("agent_must", []),
                                    }
                                    for r in rules
                                ],
                            },
                        ),
                        agents.run("evidence_gap", {"language": evidence["language"], "missing_fields": missing}),
                        return_exceptions=True,
                    )
                    for result in results:
                        if isinstance(result, BaseException):
                            raise result
                    regulation, gaps = results
                    ids = regulation.get("rule_ids")
                    available = {r["rule_id"] for r in rules}
                    if (
                        not isinstance(ids, list)
                        or not ids
                        or len(ids) > 8
                        or any(not isinstance(r, str) or r not in available for r in ids)
                    ):
                        raise ValueError("Regulation worker returned an unknown rule.")
                    case["rules"] = [r for r in rules if r["rule_id"] in set(ids) | {"GCC-EDGE-015"}]
                    case["questions"] = [QUESTIONS[field][evidence["language"] == "ar"] for field in missing][:3]
                    case["gap_result"] = gaps
                    if missing and not case.get("evidence_unavailable"):
                        transition(
                            case, "awaiting_evidence", "The assessment remains insufficient until evidence is supplied."
                        )
                    else:
                        transition(case, "drafting")
                elif stage == "drafting":
                    case["rounds"] += 1
                    case["draft"] = await agents.run(
                        "drafting",
                        {
                            "assessment": case["assessment"],
                            "rules": case["rules"],
                            "missing_fields": missing_evidence(evidence),
                            "previous_issues": (case.get("verification") or {}).get("issues", []),
                        },
                        strong=True,
                    )
                    transition(case, "verifying")
                elif stage == "verifying":
                    issues = verify_draft(case["draft"], case["rules"])
                    if case["assessment"] != tool("verifier", "outcome_lock", case_id=case_id, evidence=evidence):
                        raise ValueError("Assessment integrity check failed.")
                    judge = await agents.run(
                        "verifier",
                        {
                            "assessment": case["assessment"],
                            "rules": case["rules"],
                            "draft": {language: case["draft"][language] for language in ("en", "ar")},
                        },
                        strong=True,
                    )
                    if judge.get("supported") is not True or judge.get("issues") != []:
                        issues.append("The claim judge did not verify every claim. A human must check the sources.")
                    case["verification"] = {
                        "issues": issues,
                        "supported": not issues,
                        "judge": judge,
                        "human_calibrated": False,
                    }
                    if issues and case["rounds"] < 2:
                        transition(case, "drafting", "One redraft requested.")
                    else:
                        if issues:
                            case["escalation"] = (
                                "Two verification rounds did not establish support. Senior QA sign-off is required."
                            )
                        transition(
                            case, "awaiting_approval", case.get("escalation") or "A human must approve the advisory."
                        )
                await store.save(case)
    except (TimeoutError, CaseLimit, ValueError, TypeError, KeyError, RuntimeError, PermissionError) as exc:
        case["assessment"] = assess(case["evidence"])
        case["escalation"] = (
            str(exc)
            if isinstance(exc, CaseLimit)
            else "Automated review did not complete. A QA officer and senior reviewer must check the evidence."
        )
        verification = case.get("verification") or {"issues": [], "human_calibrated": False}
        case["verification"] = {
            **verification,
            "supported": False,
            "issues": [*verification["issues"], case["escalation"]],
        }
        case["draft"] = case.get("draft") or {
            "en": "Automated review incomplete. Inspect the evidence and assessment before recording a human decision.",
            "ar": "لم تكتمل المراجعة الآلية. تحقق من الأدلة والتقييم قبل تسجيل القرار البشري.",
            "claims": [],
        }
        transition(case, "awaiting_approval", case["escalation"])
        await store.save(case)
    finally:
        case["machine_seconds"] += time.perf_counter() - started
        await store.save(case)
        await store.release(case)
        case.pop("lease", None)
        case.pop("lease_until", None)
        log.info(
            "case_checkpoint",
            extra={
                "extra_fields": {
                    "event": "case_checkpoint",
                    "case_id": case_id,
                    "stage": case["stage"],
                    "machine_seconds": case["machine_seconds"],
                    "tokens": case["tokens"],
                    "reserved_tokens": case["reserved_tokens"],
                    "escalated": bool(case["escalation"]),
                }
            },
        )
    return case
