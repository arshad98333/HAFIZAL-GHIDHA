import json

import pytest

from evals.benchmark import check_rule, measure, percentile, summarize
from evals.cases import GOLDEN_DIR, rule_cases


def test_wrong_expected_disposition_is_detected():
    case = rule_cases()[0]
    case["expected"] = case["expected"] | {"disposition": "reject"}
    with pytest.raises(AssertionError, match="observed"):
        check_rule(case)


def test_failed_cases_remain_in_denominator():
    rows = []
    measure(rows, "probe", "success", lambda: {"ok": True})

    def broken():
        raise RuntimeError("intentional failure")

    measure(rows, "probe", "failure", broken)
    assert summarize(rows)["probe"]["passed"] == 1
    assert summarize(rows)["probe"]["total"] == 2
    assert rows[1]["error"] == "RuntimeError: intentional failure"


def test_percentile_uses_nearest_rank_without_interpolation():
    assert percentile(list(range(1, 101)), 0.95) == 95


def test_golden_ids_are_unique_and_policy_has_all_products():
    cases = rule_cases()
    assert len(cases) == len({c["id"] for c in cases}) == 91
    policy = json.loads((GOLDEN_DIR / "policy.json").read_text())
    assert set(policy["products"]) == {"finfish_seafood", "frozen_goods", "table_eggs", "chilled_dairy"}
