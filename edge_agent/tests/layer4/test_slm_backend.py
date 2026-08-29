"""Tests for fake and local llama-server SLM backends."""

import asyncio
import json

import httpx
import pytest

from edge_agent.src.layer4.slm_backend import (
    FakeSLMBackend,
    LlamaServerBackend,
    SLMCancelledError,
    SLMInvalidResponseError,
    SLMTimeoutError,
    SLMUnavailableError,
)


def test_fake_backend_returns_configured_warning() -> None:
    backend = FakeSLMBackend("Chú ý xe đang lệch làn.")

    result = asyncio.run(backend.generate("prompt", asyncio.Event()))

    assert result == "Chú ý xe đang lệch làn."
    assert backend.prompts == ["prompt"]


def test_fake_backend_cancels_before_generate() -> None:
    cancel_event = asyncio.Event()
    cancel_event.set()
    backend = FakeSLMBackend()

    with pytest.raises(SLMCancelledError, match="before"):
        asyncio.run(backend.generate("prompt", cancel_event))
    assert backend.prompts == []


def test_fake_backend_cancels_during_wait() -> None:
    async def scenario() -> None:
        started = asyncio.Event()
        release = asyncio.Event()

        async def blocking_sleep(_delay: float) -> None:
            started.set()
            await release.wait()

        cancel_event = asyncio.Event()
        backend = FakeSLMBackend(
            delay_seconds=1.0,
            sleeper=blocking_sleep,
        )
        task = asyncio.create_task(backend.generate("prompt", cancel_event))
        await started.wait()
        cancel_event.set()
        with pytest.raises(SLMCancelledError, match="during"):
            await task

    asyncio.run(scenario())


@pytest.mark.parametrize("response", ["", "   "])
def test_fake_backend_rejects_empty_response(response: str) -> None:
    backend = FakeSLMBackend(response)

    with pytest.raises(SLMInvalidResponseError):
        asyncio.run(backend.generate("prompt", asyncio.Event()))


@pytest.mark.parametrize(
    "error_type",
    [SLMUnavailableError, SLMTimeoutError],
)
def test_fake_backend_supports_typed_failures(error_type) -> None:
    backend = FakeSLMBackend(forced_error=error_type("forced"))

    with pytest.raises(error_type, match="forced"):
        asyncio.run(backend.generate("prompt", asyncio.Event()))


def test_llama_backend_uses_configured_server_and_non_streaming_chat() -> None:
    requests: list[httpx.Request] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "choices": [
                    {"message": {"content": "Chú ý nguy cơ va chạm phía trước."}}
                ]
            },
        )

    backend = LlamaServerBackend(
        "http://llama.test:8080",
        model="roadwatch-local",
        transport=httpx.MockTransport(handler),
    )

    result = asyncio.run(backend.generate("Xin cảnh báo", asyncio.Event()))

    assert result == "Chú ý nguy cơ va chạm phía trước."
    assert len(requests) == 1
    assert requests[0].url == httpx.URL(
        "http://llama.test:8080/v1/chat/completions"
    )
    payload = json.loads(requests[0].content)
    assert payload["stream"] is False
    assert payload["model"] == "roadwatch-local"
    assert payload["messages"] == [{"role": "user", "content": "Xin cảnh báo"}]


def test_llama_backend_does_not_request_when_pre_cancelled() -> None:
    call_count = 0

    async def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        return httpx.Response(200, json={})

    backend = LlamaServerBackend(
        "http://127.0.0.1:8080", transport=httpx.MockTransport(handler)
    )
    cancel_event = asyncio.Event()
    cancel_event.set()

    with pytest.raises(SLMCancelledError):
        asyncio.run(backend.generate("prompt", cancel_event))
    assert call_count == 0


def test_llama_backend_cancels_inflight_request() -> None:
    async def scenario() -> None:
        request_started = asyncio.Event()

        async def handler(_request: httpx.Request) -> httpx.Response:
            request_started.set()
            await asyncio.Event().wait()
            raise AssertionError("unreachable")

        backend = LlamaServerBackend(
            "http://127.0.0.1:8080", transport=httpx.MockTransport(handler)
        )
        cancel_event = asyncio.Event()
        task = asyncio.create_task(backend.generate("prompt", cancel_event))
        await request_started.wait()
        cancel_event.set()
        with pytest.raises(SLMCancelledError):
            await task

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("transport_error", "expected"),
    [
        (httpx.ConnectError("offline"), SLMUnavailableError),
        (httpx.ReadTimeout("slow"), SLMTimeoutError),
    ],
)
def test_llama_backend_maps_transport_failures(transport_error, expected) -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        raise transport_error

    backend = LlamaServerBackend(
        "http://127.0.0.1:8080", transport=httpx.MockTransport(handler)
    )

    with pytest.raises(expected):
        asyncio.run(backend.generate("prompt", asyncio.Event()))


@pytest.mark.parametrize(
    "body",
    [{}, {"choices": []}, {"choices": [{"message": {"content": ""}}]}],
)
def test_llama_backend_rejects_malformed_response(body) -> None:
    async def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=body)

    backend = LlamaServerBackend(
        "http://127.0.0.1:8080", transport=httpx.MockTransport(handler)
    )

    with pytest.raises(SLMInvalidResponseError):
        asyncio.run(backend.generate("prompt", asyncio.Event()))


def test_llama_backend_counts_rendered_chat_tokens() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/chat/completions/input_tokens"
        return httpx.Response(200, json={"input_tokens": 42})

    backend = LlamaServerBackend(
        "http://127.0.0.1:8080", transport=httpx.MockTransport(handler)
    )

    assert asyncio.run(backend.count_prompt_tokens("prompt")) == 42
