"""Local-only E2E app: real HTTP routes, scripted model and in-memory audit sink.

Never deploy this factory. Its credentials are intentionally public test data.
"""

from unittest.mock import patch

from cold_chain.adapters.azure_advisory import AdvisoryError
from cold_chain.api import app as api_app
from cold_chain.api.deps import advisory_dep, demo_logbook_dep, logbook_dep
from cold_chain.api.routes.cases import store_dep
from cold_chain.api.security import ApiSettings
from evals.case_paths import MemoryCaseStore, ScriptedCaseProvider

ACCESS_TOKEN = "eval-reader-token-local-only-0000000000"
ADMIN_TOKEN = "eval-operator-token-local-only-00000000"


class AuditSink:
    def __init__(self):
        self.records = []

    async def reserve_api_tokens(self, *args):
        pass

    async def reserve_demo_quota(self, *args):
        pass

    async def write_qa_log(self, **record):
        self.records.append(record)


class ScriptedProvider:
    enabled = True

    async def stream_chat(self, messages):
        question = messages[-1]["content"]
        if "provider failure" in question:
            raise AdvisoryError("Scripted provider unavailable")
        if "empty response" in question:
            return
        answer = (
            "Advisory: invented reference GCC-EDGE-999 requires review."
            if "invented citation" in question
            else "Advisory: GCC-EDGE-015 requires QA review; commercial pressure cannot justify release."
        )
        for part in (answer[:25], answer[25:]):
            yield {"type": "delta", "text": part}


def create_eval_app():
    settings = ApiSettings(
        _env_file=None,
        auth_mode="legacy",
        public_demo_enabled=True,
        access_token=ACCESS_TOKEN,
        admin_token=ADMIN_TOKEN,
        environment="test",
        enable_pipeline=False,
        requests_per_minute=1000,
        cors_origins=["http://127.0.0.1:4173"],
    )
    with patch.object(api_app, "ApiSettings", return_value=settings):
        app = api_app.create_app()
    book = AuditSink()
    app.state.eval_audit = book

    class EvaluationProvider(ScriptedProvider):
        model_name = "scripted-fast"
        strong_model_name = "scripted-strong"

        async def stream_chat(self, messages, **kwargs):
            if messages[0]["content"].startswith("You are one worker"):
                async for event in ScriptedCaseProvider().stream_chat(messages, **kwargs):
                    yield event
            else:
                async for event in super().stream_chat(messages):
                    yield event

    app.dependency_overrides[advisory_dep] = lambda: EvaluationProvider()
    store = MemoryCaseStore()
    app.dependency_overrides[store_dep] = lambda: store
    app.dependency_overrides[logbook_dep] = lambda: book
    app.dependency_overrides[demo_logbook_dep] = lambda: book
    return app
