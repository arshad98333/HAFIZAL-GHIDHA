"""Public HotpotQA supporting-document retrieval for the configured embedding model."""

import argparse
import asyncio
import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx
import numpy as np
from dotenv import load_dotenv

from .datasets import LOCK, ROOT, load_cases, sha256
from .run import source_snapshot, write_json


async def run(args):
    load_dotenv(ROOT / ".env", override=False)
    cases, _, _ = load_cases(args.hotpot, 1, args.seed)
    model = os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "text-embedding-3-large")
    endpoint = os.getenv("AZURE_OPENAI_ENDPOINT", "").rstrip("/") + "/openai/v1/embeddings"
    texts = []
    for case in cases:
        texts += [case["question"]] + [title + "\n" + " ".join(sentences) for title, sentences in case["context"]]
    vectors, requests = [], []
    started = time.perf_counter()
    error = None
    async with httpx.AsyncClient(timeout=90) as client:
        for offset in range(0, len(texts), 32):
            request_start = time.perf_counter()
            event = {"offset": offset, "count": len(texts[offset : offset + 32])}
            try:
                response = await client.post(
                    endpoint,
                    headers={"Authorization": "Bearer " + os.getenv("AZURE_OPENAI_API_KEY", "")},
                    json={"model": model, "input": texts[offset : offset + 32]},
                )
                event["http_status"] = response.status_code
                if not response.is_success:
                    error = f"http_{response.status_code}"
                else:
                    data = response.json()
                    event["usage"] = data.get("usage")
                    event["response_model"] = data.get("model")
                    ordered = sorted(data["data"], key=lambda item: item["index"])
                    if [item["index"] for item in ordered] != list(range(event["count"])):
                        raise ValueError("invalid_embedding_indices")
                    vectors.extend(item["embedding"] for item in ordered)
            except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
                error = type(exc).__name__
            event["latency_s"] = time.perf_counter() - request_start
            requests.append(event)
            if error:
                break
    rows = []
    offset = 0
    if not error:
        matrix = np.asarray(vectors, dtype=float)
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        if not np.isfinite(matrix).all() or np.any(norms == 0):
            error = "invalid_embedding_vectors"
        else:
            matrix /= norms
    for case in cases:
        row = {"id": case["id"], "status": "blocked" if error else "completed"}
        if not error:
            titles = [title for title, _ in case["context"]]
            scores = matrix[offset + 1 : offset + 1 + len(titles)] @ matrix[offset]
            ranking = sorted(zip(titles, scores.tolist()), key=lambda item: (-item[1], item[0]))
            gold_titles = {title for title, _ in case["supporting_facts"]}
            row["ranking"] = [{"title": title, "cosine": score} for title, score in ranking]
            row["support_recall_at_2"] = len(set(t for t, _ in ranking[:2]) & gold_titles) / len(gold_titles)
            row["support_recall_at_5"] = len(set(t for t, _ in ranking[:5]) & gold_titles) / len(gold_titles)
            row["all_support_at_2"] = int(gold_titles <= set(t for t, _ in ranking[:2]))
            row["reciprocal_rank"] = 1 / next(i for i, (title, _) in enumerate(ranking, 1) if title in gold_titles)
        offset += len(case["context"]) + 1
        rows.append(row)
    output = Path(args.output)
    if output.exists():
        raise ValueError("Output already exists; choose a new file to retain prior evidence.")
    output.parent.mkdir(parents=True, exist_ok=True)
    metrics = (
        None
        if error
        else {
            key: float(np.mean([row[key] for row in rows]))
            for key in ["support_recall_at_2", "support_recall_at_5", "all_support_at_2", "reciprocal_rank"]
        }
    )
    result = {
        "model": model,
        "endpoint": endpoint,
        "seed": args.seed,
        "selected_ids": [c["id"] for c in cases],
        "source_snapshot": source_snapshot(),
        "datasets_lock_sha256": sha256(LOCK.read_bytes()),
        "finished_utc": datetime.now(UTC).isoformat(),
        "elapsed_s": time.perf_counter() - started,
        "scheduled": len(cases),
        "completed": 0 if error else len(cases),
        "error": error,
        "metrics": metrics,
        "requests": requests,
        "cases": rows,
        "cost_usd": None,
        "scope": "Case-local cosine retrieval among 10 HotpotQA distractor documents; not the app keyword retriever.",
    }
    write_json(output, result)
    print(json.dumps({"model": model, "metrics": metrics, "error": error}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--hotpot", type=int, default=24)
    parser.add_argument("--seed", default="hafizal-public-v1")
    asyncio.run(run(parser.parse_args()))
