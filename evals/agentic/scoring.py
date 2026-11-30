"""Deterministic scorers. Hotpot metrics follow the upstream Apache-2.0 evaluator.

BFCL scoring here is strict JSON value matching, NOT the official AST evaluator.
See NOTICE.md for provenance and differences.
"""

import math
import re
import string
from collections import Counter


def normalize_answer(value):
    value = "".join(c for c in value.lower() if c not in string.punctuation)
    return " ".join(re.sub(r"\b(a|an|the)\b", " ", value).split())


def _prf(common, predicted, gold):
    precision = common / predicted if predicted else 0.0
    recall = common / gold if gold else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def hotpot_score(prediction, case):
    answer = normalize_answer(prediction.get("answer", ""))
    gold = normalize_answer(case["answer"])
    overlap = sum((Counter(answer.split()) & Counter(gold.split())).values())
    if answer != gold and ({answer, gold} & {"yes", "no", "noanswer"}):
        overlap = 0
    ap, ar, af = _prf(overlap, len(answer.split()), len(gold.split()))
    pred_sp = {tuple(pair) for pair in prediction.get("supporting_facts", [])}
    gold_sp = {tuple(pair) for pair in case["supporting_facts"]}
    sp, sr, sf = _prf(len(pred_sp & gold_sp), len(pred_sp), len(gold_sp))
    jp, jr = ap * sp, ar * sr
    return {
        "answer_em": float(answer == gold),
        "answer_f1": af,
        "support_em": float(pred_sp == gold_sp),
        "support_f1": sf,
        "joint_em": float(answer == gold and pred_sp == gold_sp),
        "joint_f1": 2 * jp * jr / (jp + jr) if jp + jr else 0.0,
    }


def _equal(actual, expected):
    # Python otherwise equates True and 1, including inside nested containers.
    if isinstance(actual, bool) or isinstance(expected, bool):
        return type(actual) is type(expected) and actual == expected
    if isinstance(actual, dict) and isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(_equal(actual[k], expected[k]) for k in actual)
    if isinstance(actual, list) and isinstance(expected, list):
        return len(actual) == len(expected) and all(_equal(a, b) for a, b in zip(actual, expected))
    return actual == expected


def bfcl_score(prediction, gold):
    calls = prediction.get("calls")
    if not isinstance(calls, list):
        return {"exact_call": 0.0, "tool_selection": 0.0}
    if not gold:
        return {"exact_call": float(calls == []), "tool_selection": float(calls == [])}
    # This track supports only single-call Python cases and irrelevance cases.
    expected_name, expected_args = next(iter(gold[0].items()))
    selected = len(calls) == 1 and isinstance(calls[0], dict) and calls[0].get("name") == expected_name
    exact = False
    if selected:
        args = calls[0].get("arguments")
        if isinstance(args, dict) and not (args.keys() - expected_args.keys()):
            exact = all(
                (key not in args and "" in values)
                or (key in args and any(_equal(args[key], value) for value in values))
                for key, values in expected_args.items()
            )
    return {"exact_call": float(exact), "tool_selection": float(selected)}


def wilson_interval(successes, total):
    if not total:
        return None
    z = 1.959963984540054
    p = successes / total
    denominator = 1 + z * z / total
    center = (p + z * z / (2 * total)) / denominator
    width = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denominator
    return [max(0.0, center - width), min(1.0, center + width)]
