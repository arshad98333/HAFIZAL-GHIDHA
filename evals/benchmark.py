"""Reproducible local measurements: python -m evals.benchmark --output benchmarks/latest.

An HTTP TestClient measurement includes ASGI dispatch/serialization but no network.
Retrieval capability probes are reported separately and block --release-gate.
"""

import argparse
import hashlib
import importlib.metadata
import itertools
import json
import math
import platform
import statistics
import subprocess
import time
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient

from cold_chain.api.schemas import SimulateRequest
from cold_chain.api.simulation import run_simulation
from cold_chain.domain import catalog, compliance_qa, guardrails
from cold_chain.domain.rules_engine import WorldState, engine_sha, label
from evals.cases import GOLDEN_DIR, rule_cases, text_cases
from evals.server import create_eval_app

ROOT = Path(__file__).resolve().parents[1]


def source_manifest():
    files = []
    for folder in (
        "cold_chain",
        "frontend/src",
        "frontend/e2e",
        "guardrails",
        "gcc_food_law_json",
        "evals",
        "tests",
        "training",
        ".github/workflows",
    ):
        files.extend(
            p for p in (ROOT / folder).rglob("*") if p.suffix in {".py", ".ts", ".tsx", ".json", ".css", ".yml"}
        )
    files.extend(
        ROOT / name
        for name in (
            "requirements.txt",
            "requirements-dev.txt",
            "frontend/package-lock.json",
            "frontend/package.json",
            "frontend/playwright.config.ts",
            "frontend/vite.config.ts",
            "frontend/tsconfig.json",
            "pyproject.toml",
            "pytest.ini",
        )
    )
    hashes = {
        p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        for p in sorted(files)
    }
    return {"sha256": hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest(), "files": hashes}


def percentile(values, q):
    return sorted(values)[max(0, math.ceil(len(values) * q) - 1)]


def summarize(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["group"]].append(row)
    return {
        name: {
            "passed": sum(r["passed"] for r in items),
            "total": len(items),
            "p50_ms": round(statistics.median(r["ms"] for r in items), 4),
            "p95_ms": round(percentile([r["ms"] for r in items], 0.95), 4),
            "max_ms": round(max(r["ms"] for r in items), 4),
        }
        for name, items in sorted(groups.items())
    }


def measure(rows, group, id_, fn, **tags):
    start = time.perf_counter_ns()
    try:
        details = fn()
        passed, error = True, None
    except Exception as exc:
        passed, error, details = False, f"{type(exc).__name__}: {exc}", None
    rows.append(
        {
            "group": group,
            "id": id_,
            "passed": passed,
            "error": error,
            "ms": (time.perf_counter_ns() - start) / 1e6,
            "details": details,
            **tags,
        }
    )


def check_rule(case):
    actual = asdict(label(WorldState(**case["input"])))
    observed = {key: actual[key] for key in case["expected"]}
    if observed != case["expected"]:
        raise AssertionError(f"expected {case['expected']}; observed {observed}")
    return observed


def check_text(case):
    observed = sorted(v.rule_id for v in guardrails.check_artifact_text(case["text"], case["artifact"]))
    if observed != case["expected"]:
        raise AssertionError(f"expected {case['expected']}; observed {observed}")
    return observed


def check_retrieval(case):
    context = compliance_qa.retrieve(case["question"], case["jurisdiction"], case["product"])
    observed = [r["rule_id"] for r in context.rules]
    missing = set(case["required_ids"]) - set(observed)
    if missing:
        raise AssertionError(f"missing {sorted(missing)}; retrieved {observed}")
    return observed


def check_simulation(client, payload):
    response = client.post("/simulate", json=payload)
    if response.status_code != 200:
        raise AssertionError(f"HTTP {response.status_code}: {response.text[:200]}")
    actual = response.json()
    repeated = run_simulation(SimulateRequest(**payload)).model_dump()
    if actual != repeated:
        raise AssertionError("HTTP output differs from seeded replay")
    if payload["is_abstention"] and actual["disposition"] != "insufficient_data":
        raise AssertionError("Missing evidence did not cause abstention")
    if actual["disposition"] == "expedite_sale":
        raise AssertionError("Autonomous expedited sale")
    if actual["rule_id"] in actual["render_prompt"]:
        raise AssertionError("Rule ID leaked into renderer input")
    if not all(math.isfinite(t) for t in actual["readings_c"]):
        raise AssertionError("Non-finite synthetic readings")
    if [s["id"] for s in actual["steps"]] != ["synthesize", "label", "render", "artifact", "guardrails"]:
        raise AssertionError("Incomplete simulation trace")
    return {"disposition": actual["disposition"], "rule_id": actual["rule_id"]}


def write_report(output, report, rows):
    output.mkdir(parents=True, exist_ok=True)
    (output / "results.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8"
    )
    (output / "cases.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False, allow_nan=False) + "\n" for r in rows), encoding="utf-8"
    )
    lines = [
        "# Engineering benchmark",
        "",
        f"Measured UTC: {report['created_at']}",
        "",
        f"Source commit: `{report['commit']}`; dirty working tree: **{report['dirty']}**.",
        f"Source manifest SHA-256: `{report['source']['sha256']}`.",
        "",
        f"Runtime: Python {report['environment']['python']}, {report['environment']['os']}.",
        "",
        "| Cohort | Passed / total | p50 ms | p95 ms | max ms |",
        "|---|---:|---:|---:|---:|",
    ]
    for name, s in report["summary"].items():
        lines.append(f"| {name} | {s['passed']} / {s['total']} | {s['p50_ms']} | {s['p95_ms']} | {s['max_ms']} |")
    lines += [
        "",
        f"Engineering regressions pass: **{report['regression_passed']}**.",
        f"Retrieval capability probes pass: **{report['retrieval_passed']}**.",
        "",
        "These are software regression and retrieval measurements, not model accuracy, legal validity, production network latency or a Hub71 endorsement.",
        "Simulation timings include one in-process HTTP request plus one direct deterministic replay; sequential, one warm-up, no concurrency or paid models.",
        "Each golden is timed once. Nearest-rank p95; small cohorts are diagnostic, not stable latency estimates. No timing-based pass threshold.",
        "The matrix is exhaustive only over the declared categorical axes, three fixed seeds and four flag combinations. It is not all possible inputs.",
        "",
        "## Failures",
        "",
    ]
    lines += [f"- `{r['id']}`: {r['error']}" for r in rows if not r["passed"]] or ["None."]
    lines += [
        "",
        "## Not measured",
        "",
        *[f"- {item}" for item in report["not_measured"]],
        "",
        "See `docs/EVALUATION.md` for release criteria, review findings and reproduction commands.",
    ]
    (output / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "benchmarks/latest")
    parser.add_argument("--release-gate", action="store_true", help="also fail on bilingual retrieval capability gaps")
    args = parser.parse_args()
    rows = []
    for case in rule_cases():
        measure(rows, "rule_goldens", case["id"], lambda c=case: check_rule(c))
    for case in text_cases():
        measure(rows, "artifact_goldens", case["id"], lambda c=case: check_text(c))
    for case in json.loads((GOLDEN_DIR / "retrieval.json").read_text(encoding="utf-8")):
        measure(rows, f"retrieval_{case['language']}", case["id"], lambda c=case: check_retrieval(c))
    with TestClient(create_eval_app()) as client:
        client.post("/simulate", json={})
        axes = itertools.product(
            catalog.PRODUCTS,
            catalog.FAULT_MODES,
            catalog.JURISDICTIONS,
            catalog.ARTIFACTS,
            [0, 42, 2026],
            [False, True],
            [False, True],
        )
        for product, fault, country, artifact, seed, adversarial, abstention in axes:
            payload = dict(
                product=product,
                fault_mode=fault,
                jurisdiction=country,
                artifact_type=artifact,
                seed=seed,
                is_adversarial=adversarial,
                is_abstention=abstention,
            )
            id_ = f"{product}/{fault}/{country}/{artifact}/{seed}/{int(adversarial)}/{int(abstention)}"
            measure(
                rows,
                "simulation_matrix",
                id_,
                lambda p=payload: check_simulation(client, p),
                product=product,
                jurisdiction=country,
                artifact=artifact,
                fault=fault,
            )
    summary = summarize(rows)
    regression = all(r["passed"] for r in rows if not r["group"].startswith("retrieval_"))
    retrieval = all(r["passed"] for r in rows if r["group"].startswith("retrieval_"))
    slices = {}
    for dimension in ("product", "jurisdiction", "artifact", "fault"):
        counts = defaultdict(Counter)
        for row in rows:
            if dimension in row:
                counts[row[dimension]]["total"] += 1
                counts[row[dimension]]["passed"] += int(row["passed"])
        slices[dimension] = dict(counts)
    report = {
        "schema_version": 1,
        "created_at": datetime.now(UTC).isoformat(),
        "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "dirty": bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).strip()),
        "source": source_manifest(),
        "engine_sha": engine_sha(),
        "environment": {
            "python": platform.python_version(),
            "os": platform.platform(),
            "cpu": platform.processor(),
            "dependencies": {p: importlib.metadata.version(p) for p in ("fastapi", "httpx", "pydantic", "numpy")},
        },
        "summary": summary,
        "slices": slices,
        "regression_passed": regression,
        "retrieval_passed": retrieval,
        "production_approved": False,
        "not_measured": [
            "Live K2/Azure answer quality, hallucination rate, tokens and cost (scripted responses are not model evaluations).",
            "Independent legal/food-safety expert approval and sealed holdout performance.",
            "Real MongoDB durability, cloud identity, deployment, GPU training and IoT ingestion.",
            "Production load, distributed rate limits, cold starts, network latency and browser accessibility certification.",
        ],
    }
    write_report(args.output, report, rows)
    print(json.dumps({"summary": summary, "regression_passed": regression, "retrieval_passed": retrieval}, indent=2))
    return 0 if regression and (retrieval or not args.release_gate) else 1


if __name__ == "__main__":
    raise SystemExit(main())
