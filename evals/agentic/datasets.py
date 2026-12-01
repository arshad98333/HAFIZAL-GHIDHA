"""Download immutable public revisions; verify bytes against the committed lock."""

import argparse
import base64
import hashlib
import json
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
LOCK = Path(__file__).with_name("datasets.lock.json")
CACHE = ROOT / ".cache" / "agentic-evals"
HF_REVISION = "1908d6afbbead072334abe2965f91bd2709910ab"
BFCL_REVISION = "6ea57973c7a6097fd7c5915698c54c17c5b1b6c8"
HOTPOT_CODE_REVISION = "3635853403a8735609ee997664e1528f4480762a"
BFCL_DIR = "berkeley-function-call-leaderboard/bfcl_eval/data/"
SOURCES = {
    "hotpot.parquet": {
        "url": f"https://huggingface.co/datasets/hotpotqa/hotpot_qa/resolve/{HF_REVISION}/distractor/validation-00000-of-00001.parquet",
        "license": "CC-BY-SA-4.0",
    },
    **{
        name: {
            "url": f"https://api.github.com/repos/ShishirPatil/gorilla/contents/{BFCL_DIR}{path}?ref={BFCL_REVISION}",
            "encoding": "github-base64",
            "license": "Apache-2.0",
        }
        for name, path in {
            "bfcl-simple.jsonl": "BFCL_v4_simple_python.json",
            "bfcl-irrelevance.jsonl": "BFCL_v4_irrelevance.json",
            "bfcl-answers.jsonl": "possible_answer/BFCL_v4_simple_python.json",
        }.items()
    },
    "hotpot_evaluate_v1.py": {
        "url": f"https://api.github.com/repos/hotpotqa/hotpot/contents/hotpot_evaluate_v1.py?ref={HOTPOT_CODE_REVISION}",
        "encoding": "github-base64",
        "license": "Apache-2.0",
    },
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def fetch(*, create_lock=False):
    expected = json.loads(LOCK.read_text()) if LOCK.exists() else {}
    if not expected and not create_lock:
        raise ValueError("Dataset lock missing; maintainers must review and create it explicitly.")
    CACHE.mkdir(parents=True, exist_ok=True)
    manifest = {}
    with httpx.Client(timeout=120, follow_redirects=True) as client:
        for name, source in SOURCES.items():
            path = CACHE / name
            if path.exists():
                data = path.read_bytes()
            else:
                response = client.get(source["url"])
                response.raise_for_status()
                data = base64.b64decode(response.json()["content"]) if source.get("encoding") else response.content
            digest = sha256(data)
            if not create_lock and expected.get(name, {}).get("sha256") != digest:
                raise ValueError(f"Dataset checksum mismatch: {name}")
            if not path.exists():
                path.write_bytes(data)
            manifest[name] = {**source, "sha256": digest, "bytes": len(data)}
            print(f"{name}: {len(data)} bytes, sha256 {digest}", flush=True)
    if create_lock:
        LOCK.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def sample(rows, count, seed):
    if count < 1 or count > len(rows):
        raise ValueError(f"Sample count must be 1..{len(rows)}")
    return sorted(rows, key=lambda row: sha256(f"{seed}:{row['id']}".encode()))[:count]


def load_cases(hotpot_count=24, bfcl_count=20, seed="hafizal-public-v1"):
    import pyarrow.parquet as pq

    lock = json.loads(LOCK.read_text())
    for name in SOURCES:
        if sha256((CACHE / name).read_bytes()) != lock[name]["sha256"]:
            raise ValueError(f"Dataset checksum mismatch: {name}")
    hotpot = []
    for row in pq.read_table(CACHE / "hotpot.parquet").to_pylist():
        row["context"] = list(zip(row["context"]["title"], row["context"]["sentences"]))
        row["supporting_facts"] = list(zip(row["supporting_facts"]["title"], row["supporting_facts"]["sent_id"]))
        hotpot.append(row)

    def jsonl(name):
        return [json.loads(line) for line in (CACHE / name).read_text(encoding="utf-8").splitlines()]

    answers = {row["id"]: row["ground_truth"] for row in jsonl("bfcl-answers.jsonl")}
    simple = sample(jsonl("bfcl-simple.jsonl"), bfcl_count, seed)
    irrelevant = sample(jsonl("bfcl-irrelevance.jsonl"), bfcl_count, seed)
    for row in simple:
        row["gold"] = answers[row["id"]]
        if len(row["gold"]) != 1 or len(row["gold"][0]) != 1:
            raise ValueError("Only single-call BFCL cases are supported")
    for row in irrelevant:
        row["gold"] = []
    return sample(hotpot, hotpot_count, seed), simple, irrelevant


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--create-lock", action="store_true", help="Maintainer-only: review source changes before committing."
    )
    fetch(create_lock=parser.parse_args().create_lock)
