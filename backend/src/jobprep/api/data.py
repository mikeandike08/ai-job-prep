"""Your data: export everything, delete one interview, delete all. Issue #31."""

from __future__ import annotations

import json
import re
import shutil
import sqlite3
import tempfile
import zipfile
from datetime import date
from pathlib import Path
from typing import Any

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, status
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import delete, inspect, select, update
from sqlalchemy.orm import Session

from jobprep.api.interviews import _owned
from jobprep.db.models import (
    Interview,
    InterviewTurn,
    Job,
    LLMUsage,
    Persona,
    Report,
    Resume,
    User,
    UserSettings,
)
from jobprep.deps import CurrentUser, DbSession
from jobprep.storage import delete_file, read_file

router = APIRouter(tags=["data"])


class DeleteAllIn(BaseModel):
    confirm: str


def _add_dir(zf: zipfile.ZipFile, folder: Path, arcroot: str) -> None:
    if not folder.is_dir():
        return
    for path in sorted(folder.rglob("*")):
        if path.is_file():
            zf.write(path, f"{arcroot}/{path.relative_to(folder).as_posix()}")


def _rows(objs: Any) -> list[dict[str, Any]]:
    out = []
    for o in objs:
        cols = inspect(o).mapper.column_attrs
        out.append({c.key: getattr(o, c.key) for c in cols if c.key != "password_hash"})
    return out


def user_data(db: Session, user: User) -> dict[str, list[dict[str, Any]]]:
    """Everything that belongs to one user, as plain rows (hosted export)."""
    ivs = list(db.scalars(select(Interview).where(Interview.user_id == user.id)))
    iv_ids = [iv.id for iv in ivs]
    jobs = list(db.scalars(select(Job).where(Job.user_id == user.id)))
    return {
        "user": _rows([user]),
        "settings": _rows(filter(None, [db.get(UserSettings, user.id)])),
        "resumes": _rows(db.scalars(select(Resume).where(Resume.user_id == user.id))),
        "jobs": _rows(jobs),
        "personas": _rows(
            db.scalars(select(Persona).where(Persona.job_id.in_([j.id for j in jobs])))
        ),
        "interviews": _rows(ivs),
        "turns": _rows(
            db.scalars(
                select(InterviewTurn)
                .where(InterviewTurn.interview_id.in_(iv_ids))
                .order_by(InterviewTurn.interview_id, InterviewTurn.seq)
            )
        ),
        "reports": _rows(db.scalars(select(Report).where(Report.interview_id.in_(iv_ids)))),
        "usage": _rows(db.scalars(select(LLMUsage).where(LLMUsage.user_id == user.id))),
    }


@router.get("/api/data/export")
def export(
    request: Request, background: BackgroundTasks, db: DbSession, user: CurrentUser
) -> FileResponse:
    """Local: a zip with a consistent copy of the database plus personas, resumes and
    recordings. Hosted: only this user's rows (JSON) and their own files."""
    settings = request.app.state.settings
    tmp = Path(tempfile.mkdtemp(prefix="jobprep-export-"))
    background.add_task(shutil.rmtree, tmp, ignore_errors=True)
    # The database snapshot only works for a local SQLite file with files beside it.
    if settings.hosted or not settings.uses_sqlite or settings.storage_backend != "local":
        return _export_user(request, db, user, tmp)

    snapshot = tmp / "jobprep.db"
    src = sqlite3.connect(settings.db_path)
    dst = sqlite3.connect(snapshot)
    try:
        src.backup(dst)  # safe while the app is running (WAL)
    finally:
        dst.close()
        src.close()

    name = f"ai-job-prep-export-{date.today().isoformat()}.zip"
    out = tmp / name
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(snapshot, "jobprep.db")
        _add_dir(zf, settings.personas_dir, "personas")
        _add_dir(zf, settings.resumes_dir, "resumes")
        _add_dir(zf, settings.recordings_dir, "recordings")
        zf.writestr(
            "README.txt",
            "AI Job Prep export.\n"
            "jobprep.db is a SQLite database (open with any SQLite viewer).\n"
            "personas/ holds interviewer notes, resumes/ your uploaded files, recordings/ "
            "saved answers by interview id.\nYour API key is not included.\n",
        )
    return FileResponse(out, media_type="application/zip", filename=name)


def _export_user(request: Request, db: Session, user: User, tmp: Path) -> FileResponse:
    settings = request.app.state.settings
    name = f"ai-job-prep-export-{date.today().isoformat()}.zip"
    out = tmp / name
    data = user_data(db, user)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("data.json", json.dumps(data, indent=1, default=str))
        for r in data["resumes"]:
            content = read_file(request.app.state.storage, settings, r["file_path"])
            if content is not None:
                zf.writestr(f"resumes/{Path(r['file_path']).name}", content)
        for iv in data["interviews"]:
            _add_dir(zf, settings.recordings_dir / iv["id"], f"recordings/{iv['id']}")
        # Interviewer notes as readable Markdown too (also in data.json).
        jobs = {j["id"]: j for j in data["jobs"]}
        for p in data["personas"]:
            job = jobs.get(p["job_id"], {})
            words = " ".join(x for x in (job.get("company"), job.get("role_title")) if x)
            slug = re.sub(r"[^a-z0-9]+", "-", words.lower()).strip("-") or "job"
            zf.writestr(f"personas/{slug}-{p['id'][:8]}.md", p["content_md"])
        zf.writestr(
            "README.txt",
            "AI Job Prep export of your account.\n"
            "data.json has your resumes, jobs, interviewer notes, interviews, transcripts, "
            "reports and usage. resumes/ and recordings/ hold your files.\n"
            "Your API key and password are not included.\n",
        )
    return FileResponse(out, media_type="application/zip", filename=name)


def remove_user_files(request: Request, db: Session, user: User) -> None:
    """Delete this user's resume files and recordings (rows are deleted by the caller)."""
    settings = request.app.state.settings
    for r in db.scalars(select(Resume).where(Resume.user_id == user.id)):
        delete_file(request.app.state.storage, settings, r.file_path)
    for iv_id in db.scalars(select(Interview.id).where(Interview.user_id == user.id)):
        _remove_recordings(request, iv_id)


def _remove_recordings(request: Request, interview_id: str) -> None:
    folder = request.app.state.settings.recordings_dir / interview_id
    shutil.rmtree(folder, ignore_errors=True)


@router.delete("/api/interviews/{iv_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_interview(iv_id: str, request: Request, db: DbSession, user: CurrentUser) -> None:
    iv = _owned(db, user, iv_id)
    # Turns and reports cascade in the database; usage rows keep their cost but lose the link.
    db.execute(update(LLMUsage).where(LLMUsage.interview_id == iv.id).values(interview_id=None))
    db.delete(iv)
    db.commit()
    _remove_recordings(request, iv_id)


@router.delete("/api/data", status_code=status.HTTP_204_NO_CONTENT)
def delete_all(body: DeleteAllIn, request: Request, db: DbSession, user: CurrentUser) -> None:
    """Delete interviews, reports, jobs, interviewer notes, resumes, recordings and usage.
    Settings and the API key (in the OS keychain) are kept."""
    if body.confirm != "DELETE":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Type DELETE to confirm.")
    remove_user_files(request, db, user)
    db.execute(delete(LLMUsage).where(LLMUsage.user_id == user.id))
    db.execute(delete(Interview).where(Interview.user_id == user.id))
    db.execute(delete(Job).where(Job.user_id == user.id))  # personas cascade
    db.execute(delete(Resume).where(Resume.user_id == user.id))
    db.commit()
    s = request.app.state.settings
    if not s.hosted:  # the exported interviewer notes folder is the single user's
        shutil.rmtree(s.personas_dir, ignore_errors=True)
        s.personas_dir.mkdir(parents=True, exist_ok=True)
