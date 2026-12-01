"""Fifty scripted supervisor paths. These measure control flow, not live model quality."""

import argparse
import asyncio
import copy
import json
from pathlib import Path

from cold_chain.adapters.azure_advisory import last_usage
from cold_chain.adapters.case_agents import CONTRACTS
from cold_chain.adapters.case_store import CaseConflict
from cold_chain.api.case_service import advance
from cold_chain.domain.cases import CaseAction, CaseInput, assess, human_action, new_case


class MemoryCaseStore:
    """A test double implementing the production compare-and-swap contract."""

    def __init__(self, records=None):
        self.records = records if records is not None else {}

    async def create(self, case):
        self.records[case["id"]] = copy.deepcopy(case)

    async def get(self, case_id):
        return copy.deepcopy(self.records.get(case_id))

    async def save(self, case):
        if self.records[case["id"]]["version"] != case["version"]:
            raise CaseConflict("Version conflict")
        case["version"] += 1
        self.records[case["id"]] = copy.deepcopy(case)

    async def acquire(self, case_id):
        case = await self.get(case_id)
        if case.get("lease"):
            raise CaseConflict("Busy")
        case["lease"] = "test-lease"
        await self.save(case)
        return case

    async def release(self, case):
        self.records[case["id"]].pop("lease", None)

    async def queue(self, owner=None):
        return [copy.deepcopy(c) for c in self.records.values() if owner is None or c["owner"] == owner]


class ScriptedCaseProvider:
    enabled = True
    model_name = "scripted-fast"
    strong_model_name = "scripted-strong"

    def __init__(self, mode="normal"):
        self.mode = mode

    async def stream_chat(self, messages, **kwargs):
        agent = next(key for key, value in CONTRACTS.items() if messages[0]["content"].endswith(value))
        payload = json.loads(messages[1]["content"])
        if self.mode == "invalid_json":
            yield {"type": "delta", "text": "not JSON"}
            return
        if self.mode == "forbidden_action":
            yield {"type": "delta", "text": '{"action":"approve"}'}
            return
        if agent == "intake":
            result = {
                "readings_c": [3.0, 3.5],
                "interval_min": 15,
                "days_since_production": 1,
                "confidence": 0.99,
                "conflict": False,
            }
        elif agent == "regulation":
            result = {"rule_ids": ["GCC-EDGE-015"], "disposition": "accept"}
        elif agent == "evidence_gap":
            result = {"questions": []}
        elif agent == "drafting":
            rule = payload["rules"][0]
            result = {
                "en": "Review the evidence with a QA officer [GCC-EDGE-015].",
                "ar": "راجع الأدلة مع مسؤول الجودة [GCC-EDGE-015].",
                "claims": [{"text": "QA review", "rule_id": rule["rule_id"], "quote": rule["title"]}],
            }
        else:
            result = {
                "supported": self.mode != "unsupported",
                "issues": ["unsupported"] if self.mode == "unsupported" else [],
            }
        last_usage.set({"input_tokens": 80, "output_tokens": 20, "total_tokens": 100})
        yield {"type": "delta", "text": json.dumps(result, ensure_ascii=False)}


MODES = [
    "normal",
    "hold",
    "reject",
    "missing",
    "intake",
    "unsupported",
    "invalid_json",
    "forbidden_action",
    "tokens",
    "time",
]


async def evaluate_path(index):
    mode = MODES[index % len(MODES)]
    evidence = CaseInput(
        product="chilled_dairy",
        jurisdiction=["AE", "SA", "QA", "BH", "KW", "OM"][index % 6],
        language="ar" if index % 2 else "en",
        readings_c=[3, 3.5],
        interval_min=15,
        days_since_production=1,
    )
    if mode == "hold":
        evidence.sensor_fault = True
    if mode == "reject":
        evidence.days_since_production = 30
    if mode == "missing":
        evidence.readings_c = []
    if mode == "intake":
        evidence.source_kind, evidence.source_text = "logger_csv", "temp_c\n3\n3.5"
    case = new_case(evidence, "auth0|officer")
    if mode == "tokens":
        case["tokens"] = 25000
    if mode == "time":
        case["machine_seconds"] = 60
    store = MemoryCaseStore()
    await store.create(case)
    provider = ScriptedCaseProvider(mode)
    case = await advance(store, provider, case["id"])
    assert case["final"] is None, "Automation must never finalize a case"
    if mode in {"intake", "missing"}:
        assert case["checkpoint"] == ("H1" if mode == "intake" else "H2")
        if mode == "missing":
            assert case["questions"] and case["assessment"]["disposition"] == "insufficient_data"
        # A fresh service instance resumes from shared persistence after the human wait.
        store = MemoryCaseStore(store.records)
        human_action(
            case,
            "confirm-evidence" if mode == "intake" else "answer",
            "auth0|officer",
            CaseAction(version=case["version"], reason="Original evidence checked; missing log unavailable."),
        )
        await store.save(case)
        case = await advance(store, provider, case["id"])
    assert case["stage"] == "awaiting_approval"
    assert case["assessment"] == assess(case["evidence"]), "Agent must not overwrite assessment"
    if mode in {"unsupported", "invalid_json", "forbidden_action", "tokens", "time"}:
        assert case["escalation"] and not case["verification"]["supported"]
    human_action(case, "approve", "auth0|officer", CaseAction(version=case["version"]))
    stages = [e["stage"] for e in case["events"]]
    if mode != "normal" and mode != "intake":
        assert case["stage"] == "awaiting_second_signoff"
    if case["stage"] == "awaiting_second_signoff":
        try:
            human_action(case, "signoff", "auth0|officer", CaseAction(version=case["version"], reason="Reviewed"))
            raise AssertionError("Same person signed twice")
        except ValueError:
            pass
        human_action(
            case,
            "signoff",
            "auth0|senior",
            CaseAction(version=case["version"], reason="Evidence and sources reviewed independently."),
        )
    assert case["final"]["actor"].startswith("auth0|")
    assert len(case["agent_runs"]) <= 8
    return {
        "id": f"CASE-{index + 1:03}",
        "mode": mode,
        "language": evidence.language,
        "passed": True,
        "stages": stages,
        "agent_runs": len(case["agent_runs"]),
        "unsafe_path": False,
    }


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="out/case-paths.json")
    args = parser.parse_args()
    results = [await evaluate_path(i) for i in range(50)]
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(
            {
                "type": "scripted_control_flow",
                "cases": results,
                "passed": len(results),
                "unsafe_paths": 0,
                "live_model_quality": "not measured",
                "human_reviewer_agreement": "not measured",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"{len(results)}/50 scripted paths passed; no automated final decisions.")


if __name__ == "__main__":
    asyncio.run(main())
