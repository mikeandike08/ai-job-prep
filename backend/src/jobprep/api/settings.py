"""Settings endpoints: Anthropic API key (keychain) and per-task model routing."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field

from jobprep.db.models import UserSettings
from jobprep.deps import CurrentUser, DbSession, Secrets, Validator
from jobprep.llm.routing import TaskModel, resolve_task_models
from jobprep.llm.types import Task
from jobprep.secrets import ANTHROPIC_KEY, mask

router = APIRouter(prefix="/api/settings", tags=["settings"])


class ApiKeyStatus(BaseModel):
    configured: bool
    masked: str | None = None


class ApiKeyIn(BaseModel):
    api_key: str = Field(min_length=10, max_length=500)


@router.get("/api-key")
def get_api_key_status(secrets: Secrets) -> ApiKeyStatus:
    key = secrets.get(ANTHROPIC_KEY)
    return ApiKeyStatus(configured=bool(key), masked=mask(key) if key else None)


@router.put("/api-key")
async def set_api_key(body: ApiKeyIn, secrets: Secrets, validate: Validator) -> ApiKeyStatus:
    key = body.api_key.strip()
    result = await validate(key)
    if not result.ok:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=result.detail)
    secrets.set(ANTHROPIC_KEY, key)
    return ApiKeyStatus(configured=True, masked=mask(key))


@router.delete("/api-key", status_code=status.HTTP_204_NO_CONTENT)
def delete_api_key(secrets: Secrets) -> None:
    secrets.delete(ANTHROPIC_KEY)


@router.get("/models")
def get_task_models(db: DbSession, user: CurrentUser) -> dict[Task, TaskModel]:
    row = db.get(UserSettings, user.id)
    return resolve_task_models(row.task_models if row else None)


@router.put("/models")
def set_task_models(
    body: dict[Task, TaskModel], request: Request, db: DbSession, user: CurrentUser
) -> dict[Task, TaskModel]:
    if request.app.state.settings.hosted and any(v.provider != "anthropic" for v in body.values()):
        # A local model on the hosted app would be the server's, shared by everyone.
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, detail="The hosted app uses Claude models only."
        )
    row = db.get(UserSettings, user.id)
    assert row is not None
    merged = {**(row.task_models or {}), **{k: v.model_dump() for k, v in body.items()}}
    row.task_models = merged
    db.commit()
    return resolve_task_models(merged)
