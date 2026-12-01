"""Model routing, provider fallback and verify-then-escalate, without network calls."""

import pytest

from cold_chain.adapters.azure_advisory import AdvisoryError
from cold_chain.adapters.routed_advisory import routed_stream
from cold_chain.domain import compliance_qa as qa
from cold_chain.domain.model_router import route

FAST, STRONG = "fast-model", "strong-model"


def ctx(rules=2, mismatch=False):
    return qa.RetrievedContext(
        "AE",
        "chilled_dairy",
        [{"rule_id": f"GCC-EDGE-00{i}"} for i in range(rules)],
        None,
        None,
        product_mismatch=mismatch,
    )


def test_routine_question_uses_fast_model_with_strong_fallback():
    decision = route("What temperature band applies to dairy?", ctx(), fast_model=FAST, strong_model=STRONG)
    assert (decision.tier, decision.model, decision.alternate, decision.reasons) == ("fast", FAST, STRONG, ("routine",))


@pytest.mark.parametrize(
    ("question", "kwargs", "reason"),
    [
        ("The importer wants us to release it under commercial pressure", {}, "high_risk_terms"),
        ("هل يمكن قبول الشحنة؟", {}, "arabic"),
        ("x" * 601, {}, "long_question"),
        ("Dairy band?", {"context": ctx(mismatch=True)}, "product_mismatch"),
        ("Dairy band?", {"context": ctx(rules=1)}, "weak_retrieval"),
        ("Dairy band?", {"disposition": "reject"}, "outcome_reject"),
    ],
)
def test_risk_signals_route_to_strong_model(question, kwargs, reason):
    context = kwargs.pop("context", ctx())
    decision = route(question, context, fast_model=FAST, strong_model=STRONG, **kwargs)
    assert decision.tier == "strong" and decision.model == STRONG and decision.alternate == FAST
    assert reason in decision.reasons


def test_without_strong_deployment_everything_stays_on_fast_model():
    decision = route("Release it now", ctx(), fast_model=FAST, strong_model=None)
    assert decision.model == FAST and decision.alternate is None
    assert decision.reasons[-1] == "strong_model_unconfigured"


class Provider:
    model_name = FAST

    def __init__(self, answers):
        self.answers = answers
        self.calls = []

    async def stream_chat(self, messages, model=FAST):
        self.calls.append(model)
        answer = self.answers[model]
        if isinstance(answer, Exception):
            raise answer
        yield {"type": "delta", "text": answer}


async def run(provider, decision, accept=None):
    return [event async for event in routed_stream(provider, [], decision, accept=accept)]


async def test_fallback_to_other_tier_when_first_model_fails():
    provider = Provider({STRONG: AdvisoryError("down"), FAST: "fast answer"})
    decision = route("release?", ctx(), fast_model=FAST, strong_model=STRONG)
    events = await run(provider, decision)
    assert provider.calls == [STRONG, FAST]
    assert [e["stage"] for e in events if e["type"] == "route"] == ["initial", "fallback"]
    assert events[-1] == {"type": "delta", "text": "fast answer"}


async def test_fast_answer_failing_verification_escalates_once():
    provider = Provider({FAST: "cites GCC-EDGE-999", STRONG: "cites GCC-EDGE-001"})
    decision = route("Dairy band?", ctx(), fast_model=FAST, strong_model=STRONG)
    events = await run(provider, decision, accept=lambda text: "999" not in text)
    assert provider.calls == [FAST, STRONG]
    assert [e["stage"] for e in events if e["type"] == "route"] == ["initial", "escalation"]
    assert [e for e in events if e["type"] == "delta"] == [{"type": "delta", "text": "cites GCC-EDGE-001"}]


async def test_failed_escalation_keeps_the_fast_answer():
    provider = Provider({FAST: "draft", STRONG: AdvisoryError("down")})
    decision = route("Dairy band?", ctx(), fast_model=FAST, strong_model=STRONG)
    events = await run(provider, decision, accept=lambda text: False)
    assert events[-1] == {"type": "delta", "text": "draft"}


async def test_all_models_failing_raises():
    provider = Provider({FAST: AdvisoryError("down"), STRONG: AdvisoryError("down")})
    with pytest.raises(AdvisoryError):
        await run(provider, route("Dairy band?", ctx(), fast_model=FAST, strong_model=STRONG))


async def test_ask_route_escalates_uncited_fast_answer_and_audits_routes():
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from cold_chain.api.routes.compliance import _run_chain
    from cold_chain.api.schemas import AskRequest

    provider = Provider({FAST: "No citation here.", STRONG: "GCC-EDGE-015 requires QA review."})
    provider.strong_model_name = STRONG
    book = SimpleNamespace(write_qa_log=AsyncMock())
    events = [e async for e in _run_chain(AskRequest(question="What evidence is required for fish?"), provider, book)]

    assert provider.calls == [FAST, STRONG]
    assert any(e.startswith("event: route") and '"escalation"' in e for e in events)
    assert any('"status": "succeeded"' in e for e in events)
    routes = book.write_qa_log.await_args.kwargs["steps"][0]["routes"]
    assert [r["stage"] for r in routes] == ["initial", "escalation"]
