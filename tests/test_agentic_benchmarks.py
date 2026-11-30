import json

import pytest

from evals.agentic.harness import DocumentTools, run_hotpot
from evals.agentic.scoring import bfcl_score, hotpot_score, wilson_interval


@pytest.fixture
def case():
    return {
        "id": "toy",
        "question": "Where did Ada work?",
        "answer": "London",
        "context": [["Ada", ["Ada worked in London."]], ["Noise", ["Paris is a city."]]],
        "supporting_facts": [["Ada", 0]],
        "type": "bridge",
        "level": "easy",
    }


def test_hotpot_official_normalization_and_joint(case):
    score = hotpot_score({"answer": "The London!", "supporting_facts": [["Ada", 0]]}, case)
    assert score["answer_em"] == score["joint_f1"] == 1
    score = hotpot_score({"answer": "London", "supporting_facts": [["Noise", 0]]}, case)
    assert score["answer_em"] == 1 and score["joint_f1"] == 0


def test_boolean_answers_do_not_receive_partial_credit(case):
    case["answer"] = "yes"
    assert hotpot_score({"answer": "yes London", "supporting_facts": []}, case)["answer_f1"] == 0


def test_bfcl_optional_arguments_unknown_args_and_bool():
    gold = [{"f": {"x": [3], "unit": ["", "m"]}}]
    assert bfcl_score({"calls": [{"name": "f", "arguments": {"x": 3}}]}, gold)["exact_call"] == 1
    assert bfcl_score({"calls": [{"name": "f", "arguments": {"x": 3, "extra": 1}}]}, gold)["exact_call"] == 0
    assert bfcl_score({"calls": [{"name": "f", "arguments": {"x": True}}]}, [{"f": {"x": [1]}}])["exact_call"] == 0
    assert bfcl_score({"calls": []}, [])["exact_call"] == 1
    assert bfcl_score({}, [])["exact_call"] == 0


def test_tools_cannot_read_answers_and_validate_indices(case):
    tools = DocumentTools(case["context"])
    assert "answer" not in tools.__dict__
    assert tools.execute({"action": "read", "title": "missing"})["error"] == "unknown_document"
    assert tools.execute({"action": "exec", "code": "danger"})["error"] == "unknown_tool"
    assert tools.execute({"action": "search", "query": "Ada"})["results"][0]["title"] == "Ada"


class ScriptedModel:
    def __init__(self, outputs):
        self.outputs = iter(outputs)
        self.inputs = []

    async def complete(self, messages):
        self.inputs.append(json.loads(json.dumps(messages)))
        return {"text": next(self.outputs), "usage": {"input_tokens": 1, "output_tokens": 1}, "latency_s": 0}


@pytest.mark.asyncio
async def test_gold_never_in_prompt_and_evidence_must_be_observed(case):
    case["answer"] = "SECRET_GOLD"
    model = ScriptedModel([json.dumps({"action": "final", "answer": "London", "supporting_facts": [["Ada", 0]]})])
    result = await run_hotpot(model, case, "agent", max_steps=2)
    assert "SECRET_GOLD" not in json.dumps(model.inputs)
    assert result["metrics"]["evidence_observed"] == 0
    assert result["metrics"]["grounded_success"] == 0


@pytest.mark.asyncio
async def test_bounded_loop_and_malformed_output_fail_closed(case):
    model = ScriptedModel(['{"action":"search","query":"Ada"}'] * 2)
    result = await run_hotpot(model, case, "agent", max_steps=2)
    assert result["status"] == "budget_exhausted"
    assert result["metrics"]["answer_em"] == 0
    model = ScriptedModel(["not json"])
    assert (await run_hotpot(model, case, "agent"))["status"] == "invalid_output"


@pytest.mark.asyncio
async def test_recovery_requires_retrying_faulted_read(case):
    model = ScriptedModel(
        [
            '{"action":"read","title":"Ada"}',
            '{"action":"read","title":"Ada"}',
            '{"action":"final","answer":"London","supporting_facts":[["Ada",0]]}',
        ]
    )
    result = await run_hotpot(model, case, "agent_fault")
    assert result["metrics"]["grounded_success"] == 1
    assert result["injected_faults"] == 1
    assert len(result["trajectory"]) == 3


def test_small_samples_have_honest_uncertainty():
    low, high = wilson_interval(10, 10)
    assert low < 0.75 and high == pytest.approx(1)
    assert wilson_interval(0, 0) is None


@pytest.mark.asyncio
async def test_azure_uses_final_answer_not_concatenated_commentary():
    import httpx

    from evals.agentic.providers import Provider, ProviderConfig

    def response(request):
        return httpx.Response(
            200,
            json={
                "status": "completed",
                "model": "test",
                "usage": {"total_tokens": 20},
                "output": [
                    {"type": "message", "phase": phase, "content": [{"type": "output_text", "text": text}]}
                    for phase, text in [
                        ("commentary", "DO NOT CONCATENATE"),
                        ("final_answer", '{"action":"search","query":"Ada"}'),
                    ]
                ],
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(response)) as client:
        provider = Provider(ProviderConfig("azure", "test", "https://test.invalid/responses", "secret"), client)
        result = await provider.complete([{"role": "user", "content": "test"}])
    assert result["text"] == '{"action":"search","query":"Ada"}'
    assert "secret" not in json.dumps(result)


@pytest.mark.parametrize("text", ["[]", '{"a":1,"a":2}', '{"a":NaN}', "```json\n{}\n```", "{}{}"])
def test_strict_json_rejects_ambiguous_outputs(text):
    from evals.agentic.harness import parse_object

    with pytest.raises(ValueError):
        parse_object(text)


@pytest.mark.parametrize("facts", [[["Ada", True]], [["Ada", -1]], [["Ada", "0"]], [["Ada"]], "Ada"])
def test_final_schema_rejects_invalid_citations(facts):
    from evals.agentic.harness import valid_final

    assert not valid_final({"action": "final", "answer": "London", "supporting_facts": facts})


@pytest.mark.asyncio
async def test_direct_has_all_evidence_but_agent_does_not(case):
    output = '{"action":"final","answer":"London","supporting_facts":[["Ada",0]]}'
    direct = ScriptedModel([output])
    assert (await run_hotpot(direct, case, "direct"))["metrics"]["grounded_success"] == 1
    assert "Ada worked in London." in json.dumps(direct.inputs)
    agent = ScriptedModel([output])
    await run_hotpot(agent, case, "agent")
    assert "Ada worked in London." not in json.dumps(agent.inputs)


def test_sampling_is_order_independent_and_rejects_oversampling():
    from evals.agentic.datasets import sample

    rows = [{"id": str(i)} for i in range(20)]
    assert sample(rows, 5, "seed") == sample(list(reversed(rows)), 5, "seed")
    assert sample(rows, 5, "other") != sample(rows, 5, "seed")
    with pytest.raises(ValueError):
        sample(rows, 21, "seed")


def test_failed_cases_remain_in_denominator_and_blocked_models_are_unscored():
    from evals.agentic.run import summarize

    base = {"provider": "azure", "track": "bfcl_simple", "latency_s": 1, "trajectory": []}
    result = summarize(
        [
            {**base, "status": "completed", "metrics": {"exact_call": 1}},
            {**base, "status": "provider_error", "metrics": {}},
        ]
    )[0]
    assert result["metrics"]["exact_call"] == 0.5
    assert result["scheduled"] == 2
    blocked = summarize([{**base, "status": "blocked", "metrics": {}}])[0]
    assert blocked["metrics"] == {} and blocked["attempted"] == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("code", [400, 401, 403])
async def test_provider_does_not_retry_permanent_errors(code):
    import httpx

    from evals.agentic.providers import Provider, ProviderConfig

    requests = []

    def response(request):
        requests.append(request)
        return httpx.Response(code, json={"error": "secret must not be logged"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(response)) as client:
        result = await Provider(ProviderConfig("azure", "test", "https://test.invalid", "secret"), client).complete([])
    assert len(requests) == 1 and result["error"] == f"http_{code}"
    assert "secret" not in json.dumps(result)


@pytest.mark.asyncio
async def test_provider_retry_is_bounded_and_records_attempts(monkeypatch):
    import httpx

    from evals.agentic import providers

    async def no_wait(seconds):
        pass

    monkeypatch.setattr(providers.asyncio, "sleep", no_wait)
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(429))) as client:
        result = await providers.Provider(
            providers.ProviderConfig("azure", "test", "https://test.invalid", "secret"), client
        ).complete([])
    assert result["error"] == "http_429"
    assert len(result["attempts"]) == 2


@pytest.mark.asyncio
async def test_provider_truncation_retains_usage_and_fails():
    import httpx

    from evals.agentic.providers import Provider, ProviderConfig

    payload = {"status": "incomplete", "output": [], "usage": {"output_tokens": 2048}}
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=payload))) as client:
        result = await Provider(ProviderConfig("azure", "test", "https://test.invalid", "secret"), client).complete([])
    assert result["error"] == "empty_output"
    assert result["usage"]["output_tokens"] == 2048


@pytest.mark.asyncio
async def test_bfcl_runner_hides_gold():
    from evals.agentic.run import run_bfcl

    model = ScriptedModel(['{"calls":[]}'])
    case = {"question": [[{"role": "user", "content": "Hi"}]], "function": [], "gold": [{"SECRET": {"x": ["LABEL"]}}]}
    result = await run_bfcl(model, case)
    assert "SECRET" not in json.dumps(model.inputs) and "LABEL" not in json.dumps(model.inputs)
    assert result["metrics"]["exact_call"] == 0
