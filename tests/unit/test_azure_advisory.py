import httpx
import pytest

from cold_chain.adapters.azure_advisory import AzureAdvisoryClient
from cold_chain.adapters.k2_client import K2Error
from cold_chain.config import Settings


@pytest.mark.asyncio
async def test_advisory_final_answer_and_credentials(env_settings):
    settings = Settings(azure_api_key="private-test-key", _env_file=None)
    client = AzureAdvisoryClient(settings)
    await client.aclose()

    def respond(request):
        assert request.headers["api-key"] == "private-test-key"
        return httpx.Response(
            200,
            json={
                "status": "completed",
                "output": [
                    {"type": "message", "phase": phase, "content": [{"type": "output_text", "text": text}]}
                    for phase, text in [("commentary", "ignored"), ("final_answer", "Advisory answer")]
                ],
            },
        )

    client._client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
    try:
        assert [e async for e in client.stream_chat([{"role": "user", "content": "Question"}])] == [
            {"type": "delta", "text": "Advisory answer"}
        ]
        assert "private-test-key" not in repr(settings)
    finally:
        await client.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("payload", [{"status": "incomplete", "output": []}, {"status": "completed", "output": []}])
async def test_advisory_empty_or_truncated_fails_closed(env_settings, payload):
    client = AzureAdvisoryClient(Settings(azure_api_key="private-test-key", _env_file=None))
    await client.aclose()
    client._client = httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=payload)))
    try:
        with pytest.raises(K2Error, match="complete answer"):
            [e async for e in client.stream_chat([])]
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_advisory_permanent_error_is_not_retried(env_settings):
    client = AzureAdvisoryClient(Settings(azure_api_key="private-test-key", _env_file=None))
    await client.aclose()
    requests = []

    def respond(request):
        requests.append(request)
        return httpx.Response(401, text="private-test-key")

    client._client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
    try:
        with pytest.raises(K2Error, match="unavailable") as error:
            [e async for e in client.stream_chat([])]
        assert len(requests) == 1
        assert "private-test-key" not in str(error.value)
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_advisory_timeout_is_a_stream_error(env_settings):
    client = AzureAdvisoryClient(Settings(azure_api_key="private-test-key", _env_file=None))

    async def timeout(*args, **kwargs):
        raise TimeoutError
        yield

    client._stream_chat = timeout
    try:
        with pytest.raises(K2Error, match="timed out"):
            [e async for e in client.stream_chat([])]
    finally:
        await client.aclose()
