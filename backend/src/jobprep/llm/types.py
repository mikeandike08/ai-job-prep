"""Provider-neutral request/response types (vault: Decisions/ADR-006 LLM Provider Layer.md)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, Field

Task = Literal[
    "resume_parse",
    "persona_build",
    "interview_plan",
    "interviewer_turn",
    "grade_report",
]
TASKS: tuple[Task, ...] = (
    "resume_parse",
    "persona_build",
    "interview_plan",
    "interviewer_turn",
    "grade_report",
)

Effort = Literal["low", "medium", "high", "xhigh", "max"]
StopReason = Literal["end_turn", "max_tokens", "stop_sequence", "refusal", "pause_turn", "other"]


@dataclass(frozen=True)
class Capabilities:
    """What a provider can do. App code checks these, never provider names."""

    web_search: bool = False
    pdf_input: bool = False
    prompt_caching: bool = False
    structured_output: bool = False
    reports_cost: bool = False


class SystemPart(BaseModel):
    """One block of the system prompt. Put stable parts first and mark them cacheable."""

    text: str
    cache: bool = False


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    model: str
    system: list[SystemPart] = Field(default_factory=list)
    messages: list[ChatMessage]
    max_tokens: int = 16000
    effort: Effort | None = None
    # When set and the provider supports it, enable web search capped at this many uses.
    web_search_max_uses: int | None = None


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    web_searches: int = 0

    def __add__(self, other: Usage) -> Usage:
        return Usage(
            self.input_tokens + other.input_tokens,
            self.output_tokens + other.output_tokens,
            self.cache_read_tokens + other.cache_read_tokens,
            self.cache_write_tokens + other.cache_write_tokens,
            self.web_searches + other.web_searches,
        )


# ---- streaming events -------------------------------------------------------


@dataclass(frozen=True)
class TextDelta:
    text: str
    type: Literal["text_delta"] = "text_delta"


@dataclass(frozen=True)
class Sentence:
    """A completed sentence, emitted as soon as it ends. Feeds TTS in M3."""

    text: str
    type: Literal["sentence"] = "sentence"


@dataclass(frozen=True)
class Done:
    stop_reason: StopReason
    model: str
    usage: Usage = field(default_factory=Usage)
    cost_usd: float = 0.0
    type: Literal["done"] = "done"


ChatEvent = TextDelta | Sentence | Done


@dataclass
class JsonResult[T]:
    value: T
    model: str
    usage: Usage
    cost_usd: float


@dataclass(frozen=True)
class ModelInfo:
    id: str
    display_name: str


@dataclass(frozen=True)
class HealthStatus:
    ok: bool
    detail: str
