from collections import Counter
from dataclasses import asdict
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from cold_chain.adapters.agentic_eval import self_consistency_vote
from cold_chain.cli import runner
from cold_chain.domain import gates
from cold_chain.domain.rules_engine import WorldState, label


@pytest.fixture
def allocation():
    return {
        "product": "finfish_seafood",
        "fault_mode": "in_spec",
        "count": 10,
        "language_split": {"en": 10},
        "artifact_split": {"logger_csv": 5, "chat_message": 5},
        "jurisdiction_split": {"AE": 5, "SA": 5},
        "adversarial": 0,
        "abstention": 0,
    }


def test_generation_attempt_buffer_expands_all_request_dimensions(allocation):
    requests = runner._expand_allocation(allocation, 1, attempt_buffer=1.3)

    assert len(requests) == 13
    assert len({request.rng_seed for request in requests}) == 13
    assert {request.language for request in requests} == {"en"}
    assert {request.artifact_type for request in requests} == {"logger_csv", "chat_message"}
    assert {request.jurisdiction for request in requests} == {"AE", "SA"}


@pytest.mark.asyncio
async def test_top_up_attempts_do_not_reuse_original_or_previous_round_seeds(allocation, monkeypatch):
    original = runner._expand_allocation(allocation, 1)
    cell = runner.lb.cell_key(allocation["product"], allocation["fault_mode"])
    rows = [{"cell": cell, "outcome": "dropped_screener", "rng_seed": req.rng_seed} for req in original]
    attempted_seeds = [req.rng_seed for req in original]

    async def dispatch(requests, *args):
        attempted_seeds.extend(req.rng_seed for req in requests)
        rows.extend({"cell": cell, "outcome": "dropped_screener", "rng_seed": req.rng_seed} for req in requests)

    book = SimpleNamespace(read_generation=AsyncMock(return_value=rows), flush_generation=AsyncMock())
    monkeypatch.setattr(runner, "_dispatch_generation_batch", dispatch)

    await runner._top_up_underfilled_cells(1, {"allocations": [allocation]}, book, None, None, None, "sha", None)

    assert len(attempted_seeds) > len(original)
    assert len(set(attempted_seeds)) == len(attempted_seeds)


def test_round_trip_rejects_extrema_that_erase_a_rejecting_excursion():
    state = WorldState("finfish_seafood", [2.0] + [8.0] * 95, 15, days_since_production=1)
    extracted = asdict(state) | {"readings_c": [2.0, 8.0]}
    assert label(state).disposition == "reject"
    assert label(WorldState(**extracted)).disposition != "reject"

    passed, confidence = runner._round_trip_check(state, extracted)

    assert passed is False
    assert confidence < 0.95


def test_complete_decision_inputs_survive_render_and_recovery():
    state = WorldState("finfish_seafood", [2.0, 8.0], 15, days_since_production=1, sensor_fault=True)
    prompt = runner.simulate.render_prompt(state, "en", "chat_message", "AE")
    assert "'sensor_fault': True" in prompt
    assert runner._round_trip_check(state, asdict(state)) == (True, 1.0)


@pytest.mark.parametrize("field", ["interval_min", "days_since_production", "sensor_fault"])
def test_round_trip_rejects_missing_decision_inputs(field):
    state = WorldState("finfish_seafood", [2.0, 8.0], 15, days_since_production=1, sensor_fault=True)
    extracted = asdict(state)
    del extracted[field]

    passed, confidence = runner._round_trip_check(state, extracted)

    assert passed is False
    assert confidence < 0.95


@pytest.mark.parametrize("field,value", [("interval_min", 90), ("days_since_production", 100), ("sensor_fault", False)])
def test_round_trip_rejects_changed_decision_inputs(field, value):
    state = WorldState("finfish_seafood", [2.0, 8.0], 15, days_since_production=1, sensor_fault=True)
    extracted = asdict(state) | {field: value}

    passed, confidence = runner._round_trip_check(state, extracted)

    assert passed is False
    assert confidence < 0.95


@pytest.mark.asyncio
async def test_gate_a_duplicate_rate_uses_each_artifact_buckets_own_embeddings(allocation):
    texts = ["Logger alpha", "Logger beta", "Chat alpha", "Chat beta"]
    vectors = {texts[0]: [1.0, 0.0], texts[1]: [0.0, 1.0], texts[2]: [1.0, 0.0], texts[3]: [0.0, 1.0]}
    cell = runner.lb.cell_key(allocation["product"], allocation["fault_mode"])
    rows = [
        {"cell": cell, "outcome": "kept", "rendered_text": text, "artifact_type": artifact, "disposition": "accept"}
        for text, artifact in zip(texts, ["logger_csv", "logger_csv", "chat_message", "chat_message"])
    ]
    book = SimpleNamespace(
        read_generation=AsyncMock(return_value=rows),
        read_json=AsyncMock(return_value={"language_authenticity": 4.0, "annotator_kappa": 1.0}),
    )
    azure = SimpleNamespace(embed=AsyncMock(side_effect=lambda batch: [vectors[text] for text in batch]))

    metrics = await runner._gate_a_metrics(1, {"allocations": [allocation]}, book, azure, None)

    assert metrics["near_duplicate_rate"] == 0.0


def test_zero_surviving_records_cannot_satisfy_cell_fill(allocation):
    cell = runner.lb.cell_key(allocation["product"], allocation["fault_mode"])

    deviation = gates.cell_fill_deviation_survival_adjusted({"allocations": [allocation]}, {cell: 0}, {cell: 10})

    assert deviation > gates.GATE_A["cell_fill_deviation"][1]


@pytest.mark.asyncio
@pytest.mark.parametrize("verdict", ['"pass"', "4"])
async def test_missing_judge_votes_count_against_agreement(verdict):
    azure = SimpleNamespace(
        complete=AsyncMock(side_effect=[f'{{"verdict": {verdict}}}', "invalid", "invalid", "invalid", "invalid"])
    )

    result = await self_consistency_vote(azure, "review", k=5, agreement_floor=0.8)

    assert result.agreement == pytest.approx(0.2)
    assert result.escalated is True


@pytest.mark.parametrize("scores", [{}, {"cellA": 0.79}, {"cellA": 0.0, "cellB": 1.0}])
def test_first_wave_ratchet_requires_measured_absolute_quality(scores):
    slices = gates.summarise_slices(scores, Counter())

    passed, reason = gates.ratchet_ok(slices, None)

    assert passed is False
    assert reason
