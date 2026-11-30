"""Release boundaries that must remain closed when evidence is missing."""

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from cold_chain.adapters.agentic_eval import AutoGateB, HoldoutItem, self_consistency_vote
from cold_chain.adapters.training import FoundryTrainingSubmitter, preflight_check
from cold_chain.api.routes.compliance import _run_chain
from cold_chain.api.schemas import AskRequest
from cold_chain.cli.runner import _is_holdout
from cold_chain.config import Settings
from cold_chain.domain.dataset import is_holdout
from cold_chain.domain.errors import AdapterError
from training import sft


def test_training_cli_does_not_claim_a_model_was_trained(tmp_path, monkeypatch, capsys):
    export = tmp_path / "data.jsonl"
    export.write_text(json.dumps({"state_id": "record-1", "outcome": "kept"}), encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["sft", "--wave", "1", "--base-model", "test", "--export", str(export)])
    assert sft.main() == 1
    assert "no model was trained" in capsys.readouterr().err


async def test_training_submission_fails_before_any_cloud_job(env_settings, tmp_path):
    settings = Settings(_env_file=None)
    export = tmp_path / "data.jsonl"
    export.write_text("{}\n", encoding="utf-8")
    assert not preflight_check(settings, 1, export_path=export)["ready"]
    with pytest.raises(AdapterError, match="training_implementation"):
        await FoundryTrainingSubmitter(settings).submit(1, export_path=str(export))


def test_training_dry_run_excludes_the_evaluation_split(tmp_path, monkeypatch, capsys):
    records = [{"state_id": f"state-{i}", "outcome": "kept"} for i in range(500)]
    export = tmp_path / "data.jsonl"
    export.write_text("\n".join(json.dumps(r) for r in records), encoding="utf-8")
    monkeypatch.setattr(
        "sys.argv", ["sft", "--wave", "1", "--base-model", "test", "--export", str(export), "--dry-run"]
    )
    assert sft.main() == 0
    result = json.loads(capsys.readouterr().out)
    expected = sum(_is_holdout(r["state_id"]) for r in records)
    assert expected > 0
    assert result["n_holdout_excluded"] == expected
    assert result["n_train"] == len(records) - expected


@pytest.mark.parametrize("verdict", ['"0"', "{}", "NaN", "true", "7"])
async def test_invalid_numeric_judgments_do_not_become_quality_evidence(verdict):
    azure = SimpleNamespace(complete=AsyncMock(return_value=f'{{"verdict": {verdict}}}'))
    result = await self_consistency_vote(azure, "review", 3, 0.8, score_range=(0, 1))
    assert result.consensus is None
    assert result.agreement == 0
    assert result.escalated


async def test_unavailable_judge_fails_hallucination_gate_without_crashing():
    azure = SimpleNamespace(complete=AsyncMock(return_value="not JSON"))
    item = HoldoutItem("cell", 1, "en", "AE", False, False, "logger", "accept", {"disposition": "accept"}, "")
    result = await AutoGateB(azure, 3, 0.8).run([item])
    assert result["metrics"]["hallucinated_field_rate"] == 1.0


async def test_malformed_prediction_counts_against_cell_quality():
    item = HoldoutItem("cell", 1, "en", "AE", False, False, "logger", "accept", None, "bad output")
    assert AutoGateB._macro_f1_per_cell([item]) == {"cell": 0.0}


async def test_ask_uses_one_call_and_marks_missing_citations_for_review():
    calls = []

    async def stream(messages):
        calls.append(messages)
        yield {"type": "delta", "text": "Ask a qualified QA officer for review."}

    book = SimpleNamespace(write_qa_log=AsyncMock())
    events = [
        event
        async for event in _run_chain(
            AskRequest(question="What evidence is required for fish?"), SimpleNamespace(stream_chat=stream), book
        )
    ]
    assert len(calls) == 1
    assert any('"status": "needs_review"' in event for event in events)
    assert book.write_qa_log.await_args.kwargs["status"] == "needs_review"
