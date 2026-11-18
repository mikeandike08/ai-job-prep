"""Scripted provider for tests and offline dev. Costs $0, needs no network."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from pydantic import BaseModel

from jobprep.llm.base import LLMError
from jobprep.llm.sentences import SentenceSplitter
from jobprep.llm.types import (
    Capabilities,
    ChatEvent,
    ChatRequest,
    Done,
    HealthStatus,
    JsonResult,
    ModelInfo,
    Sentence,
    TextDelta,
    Usage,
)


class FakeProvider:
    """Replays queued replies in order. Records every request it receives."""

    name = "fake"

    def __init__(
        self,
        replies: list[str] | None = None,
        json_replies: list[dict[str, Any]] | None = None,
        capabilities: Capabilities | None = None,
    ) -> None:
        self.replies = list(replies or [])
        self.json_replies = list(json_replies or [])
        self.capabilities = capabilities or Capabilities(structured_output=True)
        self.requests: list[ChatRequest] = []

    async def stream_chat(self, req: ChatRequest) -> AsyncIterator[ChatEvent]:
        self.requests.append(req)
        if not self.replies:
            raise LLMError("FakeProvider has no scripted replies left")
        text = self.replies.pop(0)
        splitter = SentenceSplitter()
        # Emit word by word to exercise streaming consumers.
        for i, word in enumerate(text.split(" ")):
            chunk = word if i == 0 else " " + word
            yield TextDelta(chunk)
            for s in splitter.feed(chunk):
                yield Sentence(s)
        for s in splitter.flush():
            yield Sentence(s)
        yield Done("end_turn", req.model, Usage(output_tokens=len(text.split())), 0.0)

    async def complete_json[T: BaseModel](self, req: ChatRequest, schema: type[T]) -> JsonResult[T]:
        self.requests.append(req)
        if not self.json_replies:
            raise LLMError("FakeProvider has no scripted JSON replies left")
        return JsonResult(schema.model_validate(self.json_replies.pop(0)), req.model, Usage(), 0.0)

    async def list_models(self) -> list[ModelInfo]:
        return [ModelInfo("fake-model", "Fake model")]

    async def check_ready(self) -> HealthStatus:
        return HealthStatus(True, "Fake provider is always ready.")
