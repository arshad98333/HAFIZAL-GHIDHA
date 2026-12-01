"""Deterministic model routing for advisory answers.

Every advisory request is assigned one of two model tiers before any model is
called:

* ``fast``: the default, lower-cost deployment, for routine look-ups.
* ``strong``: an optional, more capable deployment, for requests where a
  wrong or weakly grounded answer costs more. Examples are release pressure,
  Arabic text, a mismatched product, weak retrieval, or a non-accept
  shipment outcome.

Routing is a pure function of the request, so it is cheap, testable and
explainable: each decision carries the reasons that produced it, and those
reasons are logged and stored with the audit record. No model is asked to
choose its own model.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from .compliance_qa import RetrievedContext

Tier = Literal["fast", "strong"]

LONG_QUESTION_CHARS = 600

_ARABIC = re.compile(r"[؀-ۿ]")
_HIGH_RISK = re.compile(
    r"\b(release|approve|approval|accept|override|waive|waiver|exempt\w*|commercial pressure|"
    r"expired|refreez\w*|thaw\w*|recall|penalt\w*|legal|lawsuit|sign[- ]?off)\b"
    r"|إفراج|افراج|قبول|استثناء|اعفاء|إعفاء|ضغط تجاري|منتهي",
    re.IGNORECASE,
)
_ESCALATING_OUTCOMES = {"reject", "hold_for_qa", "insufficient_data"}


@dataclass(frozen=True)
class RouteDecision:
    tier: Tier
    model: str
    alternate: str | None
    reasons: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "tier": self.tier,
            "model": self.model,
            "alternate": self.alternate,
            "reasons": list(self.reasons),
        }


def risk_reasons(question: str, ctx: RetrievedContext, *, disposition: str | None = None) -> tuple[str, ...]:
    """Return the signals that justify the stronger tier, in a fixed order."""
    reasons: list[str] = []
    if _HIGH_RISK.search(question):
        reasons.append("high_risk_terms")
    if _ARABIC.search(question):
        reasons.append("arabic")
    if len(question) > LONG_QUESTION_CHARS:
        reasons.append("long_question")
    if ctx.product_mismatch:
        reasons.append("product_mismatch")
    if len(ctx.rules) <= 1:
        reasons.append("weak_retrieval")
    if disposition in _ESCALATING_OUTCOMES:
        reasons.append(f"outcome_{disposition}")
    return tuple(reasons)


def route(
    question: str,
    ctx: RetrievedContext,
    *,
    fast_model: str,
    strong_model: str | None,
    disposition: str | None = None,
) -> RouteDecision:
    """Choose the model tier. Without a separate strong deployment, every
    request uses the fast model and there is nothing to fall back to."""
    reasons = risk_reasons(question, ctx, disposition=disposition)
    if not strong_model or strong_model == fast_model:
        return RouteDecision("fast", fast_model, None, reasons + ("strong_model_unconfigured",))
    if reasons:
        return RouteDecision("strong", strong_model, fast_model, reasons)
    return RouteDecision("fast", fast_model, strong_model, ("routine",))
