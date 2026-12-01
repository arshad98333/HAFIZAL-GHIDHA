"""Offline replay of published scores, source fingerprints and upstream metric parity."""

import argparse
import importlib.util
import json
import math
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evals.agentic.datasets import CACHE, ROOT, load_cases, sha256
from evals.agentic.run import summarize, write_json
from evals.agentic.scoring import bfcl_score, hotpot_score


def verify(directory, source_root=None):
    directory = Path(directory)
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    result = json.loads((directory / "results.json").read_text(encoding="utf-8"))
    raw = (directory / "cases.jsonl").read_bytes()
    rows = [json.loads(line) for line in raw.decode("utf-8").splitlines()]
    spec = manifest["spec"]
    assert sha256(json.dumps(spec, sort_keys=True).encode()) == manifest["fingerprint"] == result["fingerprint"]
    assert sha256(raw) == result["cases_sha256"]
    assert len(rows) == result["recorded"] == result["scheduled"]
    assert len({r["key"] for r in rows}) == len(rows)
    source_root = Path(source_root) if source_root else ROOT
    assert all(
        sha256((source_root / path).read_bytes().replace(b"\r\n", b"\n")) == digest
        for path, digest in spec["sources"].items()
    ), "Evaluated source differs"
    assert summarize(rows) == result["summaries"], "Summary drift"
    hotpot, simple, irrelevant = load_cases(spec["hotpot"], spec["bfcl_each"], spec["seed"])
    hotpot = {c["id"]: c for c in hotpot}
    bfcl = {c["id"]: c for c in simple + irrelevant}
    # The pinned evaluator is downloaded and checksum-verified by load_cases above.
    # Its sole optional dependency is a JSON parser; substitute the standard library.
    sys.modules.setdefault("ujson", json)
    module_spec = importlib.util.spec_from_file_location("upstream_hotpot", CACHE / "hotpot_evaluate_v1.py")
    upstream = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(upstream)
    parity_cases = 0
    for row in rows:
        if row["status"] != "completed":
            assert not any(row["metrics"].values()), "Failed case received credit"
            continue
        if row["track"].startswith("bfcl_"):
            assert row["metrics"] == bfcl_score(row["prediction"], bfcl[row["case_id"]]["gold"])
        if not row["track"].startswith("hotpot_"):
            continue
        case = hotpot[row["case_id"]]
        predicted = row["prediction"]
        replay = hotpot_score(predicted, case)
        assert all(row["metrics"][key] == value for key, value in replay.items())
        official = dict.fromkeys(["em", "f1", "prec", "recall", "sp_em", "sp_f1", "sp_prec", "sp_recall"], 0.0)
        em, precision, recall = upstream.update_answer(official, predicted["answer"], case["answer"])
        sp_em, sp_precision, sp_recall = upstream.update_sp(
            official, predicted["supporting_facts"], case["supporting_facts"]
        )
        joint_p, joint_r = precision * sp_precision, recall * sp_recall
        joint_f1 = 2 * joint_p * joint_r / (joint_p + joint_r) if joint_p + joint_r else 0.0
        expected = {
            "answer_em": float(em),
            "answer_f1": official["f1"],
            "support_em": sp_em,
            "support_f1": official["sp_f1"],
            "joint_em": em * sp_em,
            "joint_f1": joint_f1,
        }
        assert all(abs(replay[k] - v) < 1e-12 for k, v in expected.items())
        parity_cases += 1
    embedding_path = directory / "embeddings.json"
    embedding_verified = False
    if embedding_path.exists():
        embedding = json.loads(embedding_path.read_text(encoding="utf-8"))
        if embedding["error"] is None:
            assert set(embedding["selected_ids"]) == set(hotpot)
            assert len(embedding["cases"]) == len(hotpot)
            for row in embedding["cases"]:
                case = hotpot[row["id"]]
                ranking = row["ranking"]
                assert sorted(x["title"] for x in ranking) == sorted(title for title, _ in case["context"])
                assert all(math.isfinite(x["cosine"]) and abs(x["cosine"]) <= 1.000001 for x in ranking)
                assert ranking == sorted(ranking, key=lambda item: (-item["cosine"], item["title"]))
                gold = {title for title, _ in case["supporting_facts"]}
                top2, top5 = ({x["title"] for x in ranking[:k]} for k in [2, 5])
                assert row["support_recall_at_2"] == len(top2 & gold) / len(gold)
                assert row["support_recall_at_5"] == len(top5 & gold) / len(gold)
                assert row["all_support_at_2"] == int(gold <= top2)
                assert row["reciprocal_rank"] == 1 / next(i for i, x in enumerate(ranking, 1) if x["title"] in gold)
            assert all(
                abs(statistics.mean(r[key] for r in embedding["cases"]) - value) < 1e-12
                for key, value in embedding["metrics"].items()
            )
            embedding_verified = True
    verified = {
        "status": "passed",
        "unique_cases": len(rows),
        "upstream_hotpot_parity_cases": parity_cases,
        "source_hashes": "match",
        "summary_replay": "match",
        "cases_sha256": sha256(raw),
        "embedding_ranking_replay": "match" if embedding_verified else "unavailable",
    }
    write_json(directory / "verification.json", verified)
    print(json.dumps(verified, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory")
    parser.add_argument("--source-root", help="Checkout of the original evaluated revision for historical replay")
    args = parser.parse_args()
    verify(args.directory, args.source_root)
