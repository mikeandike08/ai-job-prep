"""Free mode: Ollama status, model suggestions, downloads, and presets. Issues #26, #27."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from functools import lru_cache
from importlib.resources import files
from typing import Any

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from jobprep.db.models import UserSettings
from jobprep.deps import CurrentUser, DbSession, LocalOnly, Providers
from jobprep.llm.base import LLMError
from jobprep.llm.ollama_provider import OllamaProvider
from jobprep.llm.routing import (
    Preset,
    TaskModel,
    detect_preset,
    preset_task_models,
    resolve_task_models,
)
from jobprep.llm.types import Task
from jobprep.sysinfo import total_ram_gb

router = APIRouter(prefix="/api/local", tags=["free mode"], dependencies=[LocalOnly])


@lru_cache
def _tiers() -> list[dict[str, Any]]:
    raw = files("jobprep.llm").joinpath("local_models.json").read_text(encoding="utf-8")
    return json.loads(raw)["tiers"]


def suggested_tier(ram_gb: float | None) -> dict[str, Any]:
    tiers = sorted(_tiers(), key=lambda t: t["min_ram_gb"])
    if ram_gb is None:
        return tiers[1] if len(tiers) > 1 else tiers[0]
    # Machines report slightly less than their nominal size (e.g. 15.9 for 16 GB).
    return [t for t in tiers if ram_gb + 1 >= t["min_ram_gb"]][-1]


class LocalStatus(BaseModel):
    running: bool
    detail: str
    installed: list[str]
    ram_gb: float | None
    tier_label: str
    tier_note: str
    suggested: list[dict[str, Any]]
    preset: Preset | None


class PullIn(BaseModel):
    model: str = Field(min_length=1, max_length=200, pattern=r"^[\w.:/-]+$")


class PresetIn(BaseModel):
    preset: Preset
    local_model: str | None = Field(default=None, max_length=200)


def _ollama(providers) -> OllamaProvider:
    provider = providers.get("ollama")
    assert isinstance(provider, OllamaProvider) or hasattr(provider, "pull")
    return provider  # type: ignore[return-value]


@router.get("/status")
async def status(db: DbSession, user: CurrentUser, providers: Providers) -> LocalStatus:
    provider = providers.get("ollama")
    health = await provider.check_ready()
    installed: list[str] = []
    if health.ok or "no models" in health.detail:
        try:
            installed = [m.id for m in await provider.list_models()]
        except LLMError:
            installed = []
    ram = total_ram_gb()
    tier = suggested_tier(ram)
    row = db.get(UserSettings, user.id)
    return LocalStatus(
        running=health.ok or "no models" in health.detail,
        detail=health.detail,
        installed=installed,
        ram_gb=ram,
        tier_label=tier["label"],
        tier_note=tier["note"],
        suggested=tier["models"],
        preset=detect_preset(resolve_task_models(row.task_models if row else None)),
    )


@router.post("/pull")
async def pull(body: PullIn, providers: Providers) -> StreamingResponse:
    """Stream Ollama's download progress as NDJSON lines."""
    provider = _ollama(providers)

    async def gen() -> AsyncIterator[bytes]:
        try:
            async for item in provider.pull(body.model):
                yield (json.dumps(item) + "\n").encode()
        except LLMError as e:
            yield (json.dumps({"error": e.user_message}) + "\n").encode()

    return StreamingResponse(gen(), media_type="application/x-ndjson")


@router.put("/preset")
def set_preset(body: PresetIn, db: DbSession, user: CurrentUser) -> dict[Task, TaskModel]:
    from fastapi import HTTPException

    try:
        models = preset_task_models(body.preset, body.local_model)
    except ValueError as e:
        raise HTTPException(422, detail=str(e)) from e
    row = db.get(UserSettings, user.id)
    assert row is not None
    row.task_models = {t: m.model_dump() for t, m in models.items()}
    db.commit()
    return models
