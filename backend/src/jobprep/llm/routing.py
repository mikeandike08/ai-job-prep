"""Per-task provider/model routing (ADR-006) and the provider factory."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from pydantic import BaseModel

from jobprep.llm.base import LLMError, LLMProvider, NotConfiguredError
from jobprep.llm.types import TASKS, Effort, Task
from jobprep.secrets import ANTHROPIC_KEY, SecretStore

DEFAULT_MODEL = "claude-opus-5-5"


class TaskModel(BaseModel):
    provider: str = "anthropic"
    model: str = DEFAULT_MODEL
    effort: Effort | None = None


# Live interviewer turns favour latency (low effort); grading and research favour depth.
DEFAULT_TASK_MODELS: dict[Task, TaskModel] = {
    "resume_parse": TaskModel(effort="medium"),
    "persona_build": TaskModel(effort="high"),
    "interview_plan": TaskModel(effort="medium"),
    "interviewer_turn": TaskModel(effort="low"),
    "grade_report": TaskModel(effort="high"),
}


def resolve_task_models(stored: dict[str, Any] | None) -> dict[Task, TaskModel]:
    """Merge the user's saved overrides over the defaults."""
    out = dict(DEFAULT_TASK_MODELS)
    for task in TASKS:
        if stored and task in stored:
            out[task] = TaskModel.model_validate({**out[task].model_dump(), **stored[task]})
    return out


ProviderBuilder = Callable[[SecretStore], LLMProvider]


def _build_anthropic(secrets: SecretStore) -> LLMProvider:
    from jobprep.llm.anthropic_provider import AnthropicProvider

    key = secrets.get(ANTHROPIC_KEY)
    if not key:
        raise NotConfiguredError("anthropic key missing")
    return AnthropicProvider(key)


class ProviderFactory:
    """Builds providers by name. Tests register a FakeProvider under any name."""

    def __init__(self, secrets: SecretStore) -> None:
        self.secrets = secrets
        self._builders: dict[str, ProviderBuilder] = {"anthropic": _build_anthropic}
        self._overrides: dict[str, LLMProvider] = {}

    def register(self, name: str, provider: LLMProvider) -> None:
        self._overrides[name] = provider

    def get(self, name: str) -> LLMProvider:
        if name in self._overrides:
            return self._overrides[name]
        builder = self._builders.get(name)
        if builder is None:
            raise LLMError(f"unknown provider {name!r}")
        return builder(self.secrets)

    def for_task(self, task: Task, stored: dict[str, Any] | None) -> tuple[LLMProvider, TaskModel]:
        tm = resolve_task_models(stored)[task]
        return self.get(tm.provider), tm
