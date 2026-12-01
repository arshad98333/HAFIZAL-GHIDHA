"""Bilingual production-context checks and an opt-in, bounded live router measurement."""

import argparse
import asyncio
import hashlib
import json
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from cold_chain.adapters.azure_advisory import AzureAdvisoryClient, last_usage
from cold_chain.adapters.routed_advisory import routed_stream
from cold_chain.config import RuntimeSettings
from cold_chain.domain import compliance_qa as qa
from cold_chain.domain.model_router import route

DATASET = Path(__file__).parent / "golden" / "advice60.json"


def retrieval_checks():
    rows = json.loads(DATASET.read_text(encoding="utf-8"))["cases"]
    results = []
    for row in rows:
        ctx = qa.production_context(row["question"], row["jurisdiction"], row["product"])
        found = {r["rule_id"] for r in ctx.rules}
        results.append({"id": row["id"], "passed": set(row["relevant_rule_ids"]) <= found})
    return results


class RecordedClient:
    def __init__(self, client):
        self.client = client
        self.model_name, self.strong_model_name = client.model_name, client.strong_model_name
        self.calls = []

    async def stream_chat(self, messages, **kwargs):
        try:
            async for event in self.client.stream_chat(messages, **kwargs):
                yield event
        finally:
            self.calls.append({"model": kwargs.get("model", self.model_name), "usage": last_usage.get()})


async def live(output):
    rows = json.loads(DATASET.read_text(encoding="utf-8"))["cases"]
    client = AzureAdvisoryClient(RuntimeSettings())
    semaphore = asyncio.Semaphore(2)

    async def run(row):
        async with semaphore:
            recorded = RecordedClient(client)
            ctx = qa.production_context(row["question"], row["jurisdiction"], row["product"])
            decision = route(row["question"], ctx, fast_model=client.model_name, strong_model=client.strong_model_name)
            messages = qa.build_step_messages(
                qa.STEP_SYNTHESIS,
                question=row["question"],
                context_block=qa.format_context_block(ctx),
                prior_outputs={},
            )
            start, first, answer, failure = time.perf_counter(), None, "", None
            routes = []
            try:
                async for event in routed_stream(
                    recorded,
                    messages,
                    decision,
                    accept=lambda text: qa.evaluate_citations(text, ctx).all_verified,
                    stream_preview=True,
                ):
                    if event["type"] == "preview" and first is None:
                        first = time.perf_counter() - start
                    elif event["type"] == "delta":
                        answer += event["text"]
                    elif event["type"] == "route":
                        routes.append(event)
            except Exception as exc:
                failure = type(exc).__name__
            result = {
                **row,
                "answer": answer,
                "error_type": failure,
                "first_word_s": first,
                "duration_s": time.perf_counter() - start,
                "routes": routes,
                "calls": recorded.calls,
                "citation_check": qa.evaluate_citations(answer, ctx).to_dict(),
                "claims_verified": False,
            }
            print(row["id"], "completed" if answer and not failure else "failed", flush=True)
            return result

    try:
        results = await asyncio.gather(*(run(row) for row in rows))
    finally:
        await client.aclose()
    times = sorted(r["first_word_s"] for r in results if r["first_word_s"] is not None)
    calls = [call for r in results for call in r["calls"]]
    report = {
        "recorded_at": datetime.now(UTC).isoformat(),
        "dataset_sha256": hashlib.sha256(DATASET.read_bytes()).hexdigest(),
        "case_count": len(results),
        "completed": sum(bool(r["answer"]) and not r["error_type"] for r in results),
        "citation_identifiers_matched": sum(r["citation_check"]["all_verified"] for r in results),
        "first_word_p95_s": times[max(0, int(len(times) * 0.95 + 0.9999) - 1)] if times else None,
        "model_calls": dict(Counter(c["model"] for c in calls)),
        "reported_tokens": sum((c["usage"] or {}).get("total_tokens", 0) for c in calls),
        "calls_without_usage": sum(not c["usage"] for c in calls),
        "cost_usd": None,
        "human_reviewer_agreement": None,
        "semantic_answer_accuracy": None,
        "limits": "Paired development cases. Citation membership is not factual accuracy. No human calibration or account pricing supplied.",
        "results": results,
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "advice60.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "results"}, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--output", type=Path, default=Path("out/advice60"))
    args = parser.parse_args()
    results = retrieval_checks()
    if len(results) != 60 or not all(r["passed"] for r in results):
        raise SystemExit("Bilingual retrieval release gate failed")
    print("60/60 production-context checks passed")
    if args.live:
        asyncio.run(live(args.output))


if __name__ == "__main__":
    main()
