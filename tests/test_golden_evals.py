"""Public regression goldens do not substitute for independent legal validation."""

from dataclasses import asdict

import pytest

from cold_chain.domain.guardrails import check_artifact_text
from cold_chain.domain.rules_engine import WorldState, label
from evals.cases import rule_cases, text_cases


@pytest.mark.parametrize("case", rule_cases(), ids=lambda c: c["id"])
def test_rule_golden(case):
    actual = asdict(label(WorldState(**case["input"])))
    assert {key: actual[key] for key in case["expected"]} == case["expected"]


@pytest.mark.parametrize("case", text_cases(), ids=lambda c: c["id"])
def test_artifact_golden(case):
    assert sorted(v.rule_id for v in check_artifact_text(case["text"], case["artifact"])) == case["expected"]


@pytest.mark.parametrize("reading", [float("nan"), float("inf"), float("-inf")])
def test_nonfinite_readings_cannot_be_accepted(reading):
    decision = label(WorldState("finfish_seafood", [reading], 15))
    assert decision.disposition == "insufficient_data"
    assert decision.peak_temp_c is None


def test_nan_is_counted_as_missing_coverage():
    decision = label(WorldState("finfish_seafood", [2, float("nan")], 15))
    assert decision.disposition == "hold_for_qa"
    assert decision.sentinel_readings_excluded == 1
