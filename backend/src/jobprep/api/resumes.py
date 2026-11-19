"""Resume upload (local text extraction + LLM parsing). Issue #7."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import select, update

from jobprep.db.base import new_id
from jobprep.db.models import Resume, UserSettings
from jobprep.deps import CurrentUser, DbSession, Providers
from jobprep.services.resumes import (
    ResumeTooLargeError,
    UnsupportedResumeError,
    extract_text,
    parse_resume,
)
from jobprep.services.usage import record_usage
from jobprep.storage import resume_key

router = APIRouter(prefix="/api/resumes", tags=["resumes"])


class ResumeOut(BaseModel):
    id: str
    file_name: str
    parsed_profile: dict[str, Any] | None
    created_at: datetime


def _out(r: Resume) -> ResumeOut:
    return ResumeOut(
        id=r.id, file_name=r.file_name, parsed_profile=r.parsed_profile, created_at=r.created_at
    )


@router.get("/active")
def get_active(db: DbSession, user: CurrentUser) -> ResumeOut | None:
    r = db.scalars(
        select(Resume)
        .where(Resume.user_id == user.id, Resume.is_active)
        .order_by(Resume.created_at.desc())
    ).first()
    return _out(r) if r else None


@router.post("", status_code=status.HTTP_201_CREATED)
async def upload(
    file: UploadFile, request: Request, db: DbSession, user: CurrentUser, providers: Providers
) -> ResumeOut:
    data = await file.read()
    name = Path(file.filename or "resume.txt").name
    try:
        text = extract_text(name, data)
    except (ResumeTooLargeError, UnsupportedResumeError) as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(e)) from e

    settings_row = db.get(UserSettings, user.id)
    provider, tm = providers.for_task(
        "resume_parse", settings_row.task_models if settings_row else None
    )
    result = await parse_resume(provider, tm, text)

    resume_id = new_id()
    key = resume_key(resume_id, Path(name).suffix.lower())
    request.app.state.storage.put(key, data, file.content_type or "application/octet-stream")
    db.execute(update(Resume).where(Resume.user_id == user.id).values(is_active=False))
    r = Resume(
        id=resume_id,
        user_id=user.id,
        file_name=name,
        file_path=key,  # a storage key (see jobprep.storage)
        extracted_text=text,
        parsed_profile=result.value.model_dump(),
        is_active=True,
    )
    db.add(r)
    record_usage(
        db,
        user_id=user.id,
        task="resume_parse",
        provider=provider.name,
        model=result.model,
        usage=result.usage,
        cost_usd=result.cost_usd,
    )
    db.commit()
    return _out(r)
