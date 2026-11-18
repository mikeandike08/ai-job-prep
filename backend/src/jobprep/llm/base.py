"""The provider interface and its errors. All LLM calls go through this."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Protocol, runtime_checkable

from pydantic import BaseModel

from jobprep.llm.types import (
    Capabilities,
    ChatEvent,
    ChatRequest,
    HealthStatus,
    JsonResult,
    ModelInfo,
)


class LLMError(Exception):
    """Base error for provider failures. `user_message` is safe to show in the UI."""

    user_message = "The AI provider returned an error."

    def __init__(self, detail: str = "", *, user_message: str | None = None) -> None:
        super().__init__(detail or self.user_message)
        if user_message:
            self.user_message = user_message


class NotConfiguredError(LLMError):
    user_message = "No API key is set. Add one in Settings."


class AuthError(LLMError):
    user_message = "The API key was rejected. Check it in Settings."


class InsufficientCreditError(LLMError):
    user_message = "Your API account is out of credit. Add credit in the Claude Console."


class RateLimitError(LLMError):
    user_message = "Rate limited by the AI provider. Try again in a moment."


class ProviderUnavailableError(LLMError):
    user_message = "Couldn't reach the AI provider. Check your connection."


class RefusalError(LLMError):
    user_message = "The model declined to answer this request."


class TruncatedError(LLMError):
    user_message = "The model's answer was cut off (max tokens reached)."


@runtime_checkable
class LLMProvider(Protocol):
    name: str
    capabilities: Capabilities

    def stream_chat(self, req: ChatRequest) -> AsyncIterator[ChatEvent]:
        """Stream text deltas and sentences, then exactly one Done event."""
        ...

    async def complete_json[T: BaseModel](self, req: ChatRequest, schema: type[T]) -> JsonResult[T]:
        """Return a validated instance of `schema`."""
        ...

    async def list_models(self) -> list[ModelInfo]: ...

    async def check_ready(self) -> HealthStatus: ...
