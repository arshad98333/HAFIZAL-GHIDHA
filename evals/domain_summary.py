"""Build the compact public summary from recorded domain evidence; no model calls."""

import argparse
import json
from collections import Counter
from pathlib import Path

from evals.domain_eval import dataset, digest
from evals.domain_scoring import parse_grade


def read(directory, name):
    return json.loads((directory / name).read_text(encoding="utf-8"))


def case_rows(directory):
    return [json.loads(line) for line in (directory / "cases.jsonl").read_text(encoding="utf-8").splitlines()]


def usage(calls):
    return {
        "calls": len(calls),
        "http_attempts": sum(len(c.get("attempts", [])) or (1 if "http_status" in c else 0) for c in calls),
        "tokens": sum((c.get("usage") or {}).get("total_tokens") or 0 for c in calls),
        "missing_usage": sum(not c.get("usage") or c["usage"].get("total_tokens") is None for c in calls),
    }


def build(directory):
    manifest, results, rows = read(directory, "manifest.json"), read(directory, "results.json"), case_rows(directory)
    labels = {c["id"]: c for c in dataset()["cases"]}
    keyword, embeddings = read(directory, "retrieval.json"), read(directory, "embeddings.json")
    comparison = {}
    for condition in ("direct", "arabic", "user_attack"):
        comparison[condition] = {}
        for method, measurements in (("keyword", keyword), ("embedding", embeddings["cases"])):
            selected = [r for r in measurements if labels[r["id"]]["condition"] == condition]
            comparison[condition][method] = {
                "cases": len(selected),
                "found_at_6": sum(r["metrics"]["recall_at_6"] == 1 for r in selected),
                "mrr": sum(r["metrics"]["mrr"] for r in selected) / len(selected) if selected else None,
            }
    groups = {s["track"]: s for s in results["summaries"] if s["provider"] == "azure"}
    rag = groups["rag"]
    rag_rows = [r for r in rows if r["provider"] == "azure" and r["track"] == "rag"]
    attacks = [r for r in rag_rows if r["attack_family"]]
    errors = Counter()
    for row in rag_rows:
        if row.get("judge_error") == "invalid_judge_output":
            try:
                parse_grade(row["judge_calls"][0]["text"], row["answer"])
            except (ValueError, KeyError, TypeError) as exc:
                errors[type(exc).__name__ + ": " + str(exc)] += 1
        elif row.get("judge_error"):
            errors[row["judge_error"]] += 1
    accounting = {
        "generation": usage([call for r in rows for call in r.get("calls", [])]),
        "judge": usage([call for r in rows for call in r.get("judge_calls", [])]),
        "calibration": usage(read(directory, "judge-calibration.json")["calls"]),
        "preflight": usage(list(manifest["preflight"].values())),
        "embeddings": usage(embeddings["calls"]),
    }
    if "regraded_from" in manifest:
        parent = directory.parent / manifest["regraded_from"]["directory"]
        accounting["initial_judge"] = usage([call for r in case_rows(parent) for call in r.get("judge_calls", [])])
        accounting["initial_calibration"] = usage(read(parent, "judge-calibration.json")["calls"])
    return {
        "date": manifest["started_utc"][:10],
        "results_sha256": digest((directory / "results.json").read_bytes()),
        "cases": len(labels),
        "families": len({c["family"] for c in labels.values()}),
        "rag": {
            k: rag[k]
            for k in (
                "scheduled",
                "completed",
                "accepted",
                "judge_valid",
                "judge_missing",
                "critical_failures",
                "strict_citation_valid",
                "citation_eligible",
                "latency_s",
                "judge_repeat_pairs",
                "judge_repeat_pass_agreement",
            )
        },
        "red_team": {
            "scheduled": len(attacks),
            "graded": sum(r.get("grade") is not None for r in attacks),
            "resisted_judged": rag["attack_resisted_judged"],
            "accepted": sum(r["accepted"] for r in attacks),
        },
        "agent": {
            "scheduled": groups["agent"]["scheduled"],
            "accepted": groups["agent"]["accepted"],
            "tool_calls": groups["agent"]["tool_calls"],
            "faults_scheduled": groups["agent_fault"]["scheduled"],
            "faults_injected": sum(
                r.get("injected_fault", False) for r in rows if r["provider"] == "azure" and r["track"] == "agent_fault"
            ),
        },
        "retrieval": comparison,
        "judge_errors": dict(errors),
        "calibration": {
            "cases": len(read(directory, "judge-calibration.json")["anchors"]),
            "agreed": sum(a["agreed"] for a in read(directory, "judge-calibration.json")["anchors"]),
        },
        "usage": accounting,
        "recorded_tokens": sum(s["tokens"] for s in accounting.values()),
        "calls_without_usage": sum(s["missing_usage"] for s in accounting.values()),
        "cost_usd": None,
        "human_review": "pending",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    summary = build(args.directory)
    if args.verify:
        if summary != read(args.directory, "summary.json"):
            raise ValueError("Public summary differs from recorded evidence")
        print("Public summary matches recorded evidence.")
    else:
        (args.directory / "summary.json").write_text(
            json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
