"""Per-task provider/model routing (ADR-006) and the provider factory."""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any, Literal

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
    # medium: research thinking is billed as Opus output ($20/M); high mostly re-reads results.
    "persona_build": TaskModel(effort="medium"),
    "interview_plan": TaskModel(effort="medium"),
    "interviewer_turn": TaskModel(effort="low"),
    "grade_report": TaskModel(effort="high"),
}


Preset = Literal["best", "hybrid", "free"]
# Tasks that run on the local model in Hybrid: the high-volume conversation.
HYBRID_LOCAL_TASKS: tuple[Task, ...] = ("interview_plan", "interviewer_turn")


def preset_task_models(preset: Preset, local_model: str | None) -> dict[Task, TaskModel]:
    """Best: all Claude. Hybrid: conversation local, research/parsing/grading on Claude.
    Free: everything local (no web research)."""
    out = dict(DEFAULT_TASK_MODELS)
    if preset == "best":
        return out
    if not local_model:
        raise ValueError("A local model is required for Hybrid and Free.")
    local_tasks = HYBRID_LOCAL_TASKS if preset == "hybrid" else TASKS
    for task in local_tasks:
        out[task] = TaskModel(provider="ollama", model=local_model, effort=None)
    return out


def detect_preset(models: dict[Task, TaskModel]) -> Preset | None:
    providers = {t: m.provider for t, m in models.items()}
    if all(p == "anthropic" for p in providers.values()):
        return "best"
    if all(p == "ollama" for p in providers.values()):
        return "free"
    local = {t for t, p in providers.items() if p == "ollama"}
    return "hybrid" if local == set(HYBRID_LOCAL_TASKS) else None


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

    def __init__(self, secrets: SecretStore, *, ollama_url: str | None = None) -> None:
        from jobprep.llm.ollama_provider import DEFAULT_URL, OllamaProvider

        self.secrets = secrets
        self.ollama_url = ollama_url or DEFAULT_URL
        self._ollama: OllamaProvider | None = None

        def _build_ollama(_: SecretStore) -> LLMProvider:
            if self._ollama is None:  # one shared HTTP client
                self._ollama = OllamaProvider(self.ollama_url)
            return self._ollama

        self._builders: dict[str, ProviderBuilder] = {
            "anthropic": _build_anthropic,
            "ollama": _build_ollama,
        }
        self._overrides: dict[str, LLMProvider] = {}

    def with_secrets(self, secrets: SecretStore) -> ProviderFactory:
        """The same factory reading API keys from another store (hosted mode: one per user).
        Shares registered overrides and the Ollama client."""
        clone = copy.copy(self)
        clone.secrets = secrets
        return clone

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
