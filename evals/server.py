"""Local-only E2E app: real HTTP routes, scripted model and in-memory audit sink.

Never deploy this factory. Its credentials are intentionally public test data.
"""

from unittest.mock import patch

from cold_chain.adapters.k2_client import K2Error
from cold_chain.api import app as api_app
from cold_chain.api.deps import k2_dep, logbook_dep
from cold_chain.api.security import ApiSettings

ACCESS_TOKEN = "eval-reader-token-local-only-0000000000"
ADMIN_TOKEN = "eval-operator-token-local-only-00000000"


class AuditSink:
    def __init__(self):
        self.records = []

    async def write_qa_log(self, **record):
        self.records.append(record)


class ScriptedProvider:
    enabled = True

    async def stream_chat(self, messages):
        question = messages[-1]["content"]
        if "provider failure" in question:
            raise K2Error("Scripted provider unavailable")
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
    app.dependency_overrides[k2_dep] = lambda: ScriptedProvider()
    app.dependency_overrides[logbook_dep] = lambda: book
    return app
