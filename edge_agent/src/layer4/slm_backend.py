"""Non-streaming Small Language Model backends for Layer 4."""

import asyncio
from collections.abc import Awaitable, Callable
from contextlib import suppress
from typing import Any, Protocol
from urllib.parse import urlparse

import httpx

from .config import DEFAULT_CONFIG

AsyncSleeper = Callable[[float], Awaitable[None]]


class SLMError(RuntimeError):
    """Base class for typed SLM failures."""


class SLMUnavailableError(SLMError):
    """The configured local backend could not serve the request."""


class SLMTimeoutError(SLMError):
    """The configured functional request timeout elapsed."""


class SLMCancelledError(SLMError):
    """Generation was cancelled or discarded because of a critical event."""


class SLMInvalidResponseError(SLMError):
    """The backend returned a response that cannot be used as warning text."""


class SLMBackend(Protocol):
    """Backend contract consumed by the future Layer 4 orchestrator."""

    async def generate(self, prompt: str, cancel_event: asyncio.Event) -> str:
        """Generate one complete, non-streaming warning."""


class FakeSLMBackend:
    """Configurable, deterministic SLM backend for unit and integration tests."""

    def __init__(
        self,
        response: str = "Chú ý nguy cơ va chạm phía trước.",
        *,
        delay_seconds: float = 0.0,
        sleeper: AsyncSleeper = asyncio.sleep,
        forced_error: Exception | None = None,
    ) -> None:
        if delay_seconds < 0:
            raise ValueError("delay_seconds cannot be negative")
        self.response = response
        self.delay_seconds = delay_seconds
        self.sleeper = sleeper
        self.forced_error = forced_error
        self.prompts: list[str] = []

    async def generate(self, prompt: str, cancel_event: asyncio.Event) -> str:
        if cancel_event.is_set():
            raise SLMCancelledError("SLM generation cancelled before start")
        self.prompts.append(prompt)

        if self.delay_seconds:
            sleep_task = asyncio.create_task(self.sleeper(self.delay_seconds))
            cancel_task = asyncio.create_task(cancel_event.wait())
            try:
                done, _ = await asyncio.wait(
                    {sleep_task, cancel_task}, return_when=asyncio.FIRST_COMPLETED
                )
                if cancel_task in done and cancel_event.is_set():
                    raise SLMCancelledError("SLM generation cancelled during wait")
                await sleep_task
            finally:
                for task in (sleep_task, cancel_task):
                    if not task.done():
                        task.cancel()
                await asyncio.gather(
                    sleep_task, cancel_task, return_exceptions=True
                )

        if cancel_event.is_set():
            raise SLMCancelledError("SLM result discarded after cancellation")
        if self.forced_error is not None:
            raise self.forced_error
        return _validate_warning_content(self.response)


class LlamaServerBackend:
    """Async adapter for a configured local llama.cpp HTTP server."""

    def __init__(
        self,
        base_url: str,
        *,
        model: str = "local",
        max_output_tokens: int = DEFAULT_CONFIG.slm_max_output_tokens,
        temperature: float = DEFAULT_CONFIG.slm_temperature,
        timeout_seconds: float = DEFAULT_CONFIG.slm_request_timeout_seconds,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        parsed = urlparse(base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("base_url must be an absolute HTTP(S) URL")
        if not model.strip():
            raise ValueError("model cannot be empty")
        if max_output_tokens <= 0:
            raise ValueError("max_output_tokens must be greater than zero")
        if temperature < 0:
            raise ValueError("temperature cannot be negative")
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be greater than zero")

        self.base_url = base_url.rstrip("/")
        self.model = model
        self.max_output_tokens = max_output_tokens
        self.temperature = temperature
        self.timeout_seconds = timeout_seconds
        self.transport = transport

    async def generate(self, prompt: str, cancel_event: asyncio.Event) -> str:
        if cancel_event.is_set():
            raise SLMCancelledError("SLM generation cancelled before request")

        payload = self._chat_payload(prompt)
        body = await self._post_json(
            "/v1/chat/completions", payload, cancel_event=cancel_event
        )
        try:
            content = body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise SLMInvalidResponseError(
                "llama-server response is missing choices[0].message.content"
            ) from exc
        return _validate_warning_content(content)

    async def count_prompt_tokens(self, prompt: str) -> int:
        """Count the fully rendered chat prompt using llama-server's tokenizer."""

        cancel_event = asyncio.Event()
        body = await self._post_json(
            "/v1/chat/completions/input_tokens",
            self._chat_payload(prompt),
            cancel_event=cancel_event,
        )
        token_count = body.get("input_tokens") if isinstance(body, dict) else None
        if not isinstance(token_count, int) or token_count < 0:
            raise SLMInvalidResponseError(
                "llama-server token response is missing a valid input_tokens value"
            )
        return token_count

    def _chat_payload(self, prompt: str) -> dict[str, Any]:
        return {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": self.max_output_tokens,
            "temperature": self.temperature,
            "stream": False,
        }

    async def _post_json(
        self,
        path: str,
        payload: dict[str, Any],
        *,
        cancel_event: asyncio.Event,
    ) -> Any:
        request_task: asyncio.Task[httpx.Response] | None = None
        cancel_task: asyncio.Task[bool] | None = None
        try:
            async with httpx.AsyncClient(
                base_url=self.base_url,
                timeout=self.timeout_seconds,
                transport=self.transport,
                trust_env=False,
            ) as client:
                request_task = asyncio.create_task(client.post(path, json=payload))
                cancel_task = asyncio.create_task(cancel_event.wait())
                done, _ = await asyncio.wait(
                    {request_task, cancel_task}, return_when=asyncio.FIRST_COMPLETED
                )
                if cancel_task in done and cancel_event.is_set():
                    request_task.cancel()
                    with suppress(asyncio.CancelledError):
                        await request_task
                    raise SLMCancelledError("SLM request cancelled during generation")

                cancel_task.cancel()
                with suppress(asyncio.CancelledError):
                    await cancel_task
                response = await request_task
                response.raise_for_status()
                if cancel_event.is_set():
                    raise SLMCancelledError("SLM response discarded after cancellation")
                try:
                    return response.json()
                except ValueError as exc:
                    raise SLMInvalidResponseError(
                        "llama-server returned invalid JSON"
                    ) from exc
        except SLMError:
            raise
        except httpx.TimeoutException as exc:
            raise SLMTimeoutError("llama-server request timed out") from exc
        except (httpx.HTTPStatusError, httpx.RequestError) as exc:
            raise SLMUnavailableError(f"llama-server request failed: {exc}") from exc
        finally:
            cleanup_tasks: list[asyncio.Task[object]] = []
            if cancel_task is not None and not cancel_task.done():
                cancel_task.cancel()
                cleanup_tasks.append(cancel_task)
            if request_task is not None and not request_task.done():
                request_task.cancel()
                cleanup_tasks.append(request_task)
            if cleanup_tasks:
                await asyncio.gather(*cleanup_tasks, return_exceptions=True)


def _validate_warning_content(content: object) -> str:
    if not isinstance(content, str) or not content.strip():
        raise SLMInvalidResponseError("SLM response content must be a non-empty string")
    return content.strip()
