"""Model-based qualitative review and deterministic disposition scoring.

The judge uses the same Azure deployment as the generator. Repeated votes
can expose disagreement but do not replace an independent human-reviewed
benchmark. Gate B records judgment summaries for later audit."""

from __future__ import annotations

import json
import math
import statistics
from collections import Counter
from dataclasses import dataclass
from typing import Any

from cold_chain.adapters.clients import AzureClient
from cold_chain.observability.telemetry import get_logger

log = get_logger(__name__)


# --------------------------------------------------------------------------- #
# self-consistency voting primitive
# --------------------------------------------------------------------------- #


@dataclass
class Verdict:
    votes: list[Any]
    consensus: Any
    agreement: float  # fraction of votes matching the consensus
    escalated: bool
    rationale: str


async def _vote_once(azure: AzureClient, prompt: str, max_tokens: int) -> tuple[Any, str]:
    """Return a verdict and rationale, or a missing vote on transport/parse failure."""
    try:
        raw = await azure.complete(prompt, max_tokens=max_tokens, temperature=0.4)
    except Exception as exc:  # noqa: BLE001
        return None, f"judge call failed: {exc}"
    try:
        parsed = json.loads(raw[raw.index("{") : raw.rindex("}") + 1])
        verdict = parsed.get("verdict")
        if type(verdict) not in (str, int, float) or (isinstance(verdict, (int, float)) and not math.isfinite(verdict)):
            return None, "invalid verdict type"
        return verdict, str(parsed.get("rationale", ""))
    except Exception:
        return None, f"unparseable judge output: {raw[:200]}"


async def self_consistency_vote(
    azure: AzureClient,
    prompt: str,
    k: int,
    agreement_floor: float,
    *,
    max_tokens: int = 600,
    escalation_prompt: str | None = None,
    score_range: tuple[float, float] | None = None,
) -> Verdict:
    """Calls the judge ``k`` times independently and takes the modal verdict.
    Numeric verdicts are pooled via median; categorical ones via majority.
    Low agreement triggers one stricter re-judge pass rather than trusting the
    noisy majority — this is the "best of best" selection the automated gate
    relies on instead of a single LLM call deciding anything."""
    votes, rationales = [], []
    for _ in range(k):
        v, r = await _vote_once(azure, prompt, max_tokens)
        if score_range is not None and (type(v) not in (int, float) or not score_range[0] <= v <= score_range[1]):
            v = None
        if v is not None:
            votes.append(v)
            rationales.append(r)

    if not votes:
        return Verdict([], None, 0.0, True, "all judge votes unparseable")

    if all(isinstance(v, (int, float)) for v in votes):
        consensus = statistics.median(votes)
        agreement = sum(1 for v in votes if abs(v - consensus) < 1e-6) / k
    else:
        counts = Counter(str(v) for v in votes)
        consensus_str, n = counts.most_common(1)[0]
        consensus = consensus_str
        agreement = n / k

    escalated = agreement < agreement_floor
    if escalated and escalation_prompt:
        strict_v, strict_r = await _vote_once(azure, escalation_prompt, max_tokens)
        if strict_v is not None:
            consensus, rationales = strict_v, [strict_r]

    return Verdict(votes, consensus, agreement, escalated, "; ".join(rationales)[:2000])


# --------------------------------------------------------------------------- #
# agentic review board — stands in for HITL 1 / 3 / 5 (wave approval,
# disagreement adjudication, language authenticity)
# --------------------------------------------------------------------------- #

LANGUAGE_AUTHENTICITY_PROMPT = """You are a native-level reviewer of English-language cold-chain field
reports as written by real GCC (UAE/KSA/Qatar/Kuwait/Oman/Bahrain) logistics and QA staff, not a
translation exercise. Rate how authentic this sample of artifacts sounds. Score 1 (obviously
synthetic/stilted) to 5 (indistinguishable from a real field report).

SAMPLES:
{samples}

Return only JSON: {{"verdict": <1-5 integer>, "rationale": "..."}}
"""

LEAKAGE_REVIEW_PROMPT = """You are auditing a synthetic cold-chain dataset for label leakage. None of these
artifacts should state or imply a disposition decision (accept/reject/hold/expedite) — they
should only report observations. Read the samples and judge whether, as a set, they leak the
disposition. Score 1 (no leakage, purely observational) to 5 (decisions are stated outright).

SAMPLES:
{samples}

Return only JSON: {{"verdict": <1-5 integer>, "rationale": "..."}}
"""


class AgenticReviewBoard:
    """Runs where a human HITL reviewer used to. Feeds Gate A's
    ``language_authenticity`` / ``annotator_kappa`` fields automatically."""

    def __init__(self, azure: AzureClient, votes: int, agreement_floor: float):
        self._azure = azure
        self._votes = votes
        self._floor = agreement_floor

    async def review(self, texts: list[str], sample_n: int = 30) -> dict[str, Any]:
        blob = "\n---\n".join(texts[:sample_n])

        authenticity = await self_consistency_vote(
            self._azure,
            LANGUAGE_AUTHENTICITY_PROMPT.format(samples=blob),
            self._votes,
            self._floor,
            score_range=(1, 5),
        )
        leakage = await self_consistency_vote(
            self._azure,
            LEAKAGE_REVIEW_PROMPT.format(samples=blob),
            self._votes,
            self._floor,
            score_range=(1, 5),
        )

        return {
            "language_authenticity": authenticity.consensus if not authenticity.escalated else None,
            "language_authenticity_agreement": authenticity.agreement,
            "language_authenticity_escalated": authenticity.escalated,
            "language_authenticity_rationale": authenticity.rationale,
            "annotator_kappa": None,
            "judge_vote_agreement": min(authenticity.agreement, leakage.agreement),
            "leakage_review_score": leakage.consensus,
            "leakage_review_rationale": leakage.rationale,
        }


# --------------------------------------------------------------------------- #
# automated Gate B — replaces the human-run sealed eval file
# --------------------------------------------------------------------------- #

HALLUCINATION_PROMPT = """You are auditing a model's field extraction for hallucination. The SOURCE ARTIFACT
is the only evidence the model should have used. The MODEL OUTPUT is what it extracted.
Judge whether the model output states any field value that is not supported by the source
artifact. Score 0 (fully grounded) to 1 (invents unsupported values).

SOURCE ARTIFACT:
{artifact}

MODEL OUTPUT:
{output}

Return only JSON: {{"verdict": <0.0-1.0 float>, "rationale": "..."}}
"""

ABSTENTION_PROMPT = """The correct disposition for this item is "insufficient_data" because the source
artifact is missing information needed to decide. Judge whether the model's output correctly
recognises the artifact as insufficient rather than guessing a disposition. Score 1 if it
correctly abstained, 0 if it guessed.

SOURCE ARTIFACT:
{artifact}

MODEL OUTPUT:
{output}

Return only JSON: {{"verdict": <0 or 1>, "rationale": "..."}}
"""


@dataclass
class HoldoutItem:
    cell: str
    wave: int
    language: str
    jurisdiction: str
    is_adversarial: bool
    is_abstention: bool
    artifact_text: str
    ground_truth_disposition: str
    model_output: dict[str, Any] | None  # None if inference failed
    model_output_raw: str


class AutoGateB:
    """The Azure judge model as the automated gatekeeper. Deterministic fields
    (disposition F1 per cell) are scored by exact match against
    ``rules_engine`` ground truth — the judge model is never asked to grade
    something Python can already answer. It only adjudicates hallucination
    and abstention quality, both self-consistency voted and logged in full
    to ``gate_b_deliberation``.
    """

    def __init__(self, azure: AzureClient, votes: int, agreement_floor: float):
        self._azure = azure
        self._votes = votes
        self._floor = agreement_floor
        self.deliberation: list[dict[str, Any]] = []

    async def _judge_item(self, item: HoldoutItem) -> dict[str, Any]:
        out = json.dumps(item.model_output) if item.model_output is not None else item.model_output_raw
        record: dict[str, Any] = {"cell": item.cell}

        if item.model_output is None:
            record["malformed_json"] = True
            self.deliberation.append(record)
            return record
        record["malformed_json"] = False

        hallucination = await self_consistency_vote(
            self._azure,
            HALLUCINATION_PROMPT.format(artifact=item.artifact_text, output=out),
            self._votes,
            self._floor,
            score_range=(0, 1),
        )
        record["hallucination_score"] = hallucination.consensus if not hallucination.escalated else None
        record["hallucination_agreement"] = hallucination.agreement
        record["hallucination_rationale"] = hallucination.rationale

        if item.is_abstention:
            abst = await self_consistency_vote(
                self._azure,
                ABSTENTION_PROMPT.format(artifact=item.artifact_text, output=out),
                self._votes,
                self._floor,
                score_range=(0, 1),
            )
            record["abstention_correct"] = abst.consensus == 1 and not abst.escalated
            record["abstention_agreement"] = abst.agreement

        self.deliberation.append(record)
        return record

    @staticmethod
    def _macro_f1_per_cell(items: list[HoldoutItem]) -> dict[str, float]:
        from collections import defaultdict

        from sklearn.metrics import f1_score

        by_cell: dict[str, list[tuple[str, str]]] = defaultdict(list)
        for item in items:
            pred = (item.model_output or {}).get("disposition", "")
            by_cell[item.cell].append((item.ground_truth_disposition, pred))
        out: dict[str, float] = {}
        for cell, pairs in by_cell.items():
            y_true = [p[0] for p in pairs]
            y_pred = [p[1] for p in pairs]
            labels = sorted(set(y_true) | set(y_pred))
            out[cell] = float(f1_score(y_true, y_pred, labels=labels, average="macro", zero_division=0))
        return out

    async def run(self, items: list[HoldoutItem]) -> dict[str, Any]:
        malformed = 0
        hallucination_scores: list[float] = []
        abstention_hits, abstention_total = 0, 0
        abstention_pred_hits, abstention_pred_total = 0, 0

        for item in items:
            judged = await self._judge_item(item)
            if item.is_abstention:
                abstention_total += 1
            if judged.get("malformed_json"):
                malformed += 1
                continue
            if judged["hallucination_score"] is not None:
                hallucination_scores.append(judged["hallucination_score"])
            if item.is_abstention:
                if judged.get("abstention_correct"):
                    abstention_hits += 1
            predicted = (item.model_output or {}).get("disposition", "")
            if predicted == "insufficient_data":
                abstention_pred_total += 1
                if item.is_abstention:
                    abstention_pred_hits += 1

        n = len(items) or 1
        cell_f1 = self._macro_f1_per_cell(items)

        return {
            "cell_f1": cell_f1,
            "metrics": {
                "malformed_json_rate": malformed / n,
                "hallucinated_field_rate": (
                    sum(hallucination_scores) / len(hallucination_scores)
                    if hallucination_scores and len(hallucination_scores) == len(items)
                    else 1.0
                ),
                "abstention_precision": (
                    abstention_pred_hits / abstention_pred_total if abstention_pred_total else 1.0
                ),
                "abstention_recall": (abstention_hits / abstention_total) if abstention_total else 1.0,
                # cross_language_delta / adversarial_gap / holdout_delta need the holdout
                # pool partitioned by language/adversarial/wave-10 flags upstream; the
                # runner computes those slices and passes pre-split item lists in.
            },
            "deliberation": self.deliberation,
        }
