"""Your data: export everything, delete one interview, delete all. Issue #31."""

from __future__ import annotations

import shutil
import sqlite3
import tempfile
import zipfile
from datetime import date
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, status
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import delete, select, update

from jobprep.api.interviews import _owned
from jobprep.db.models import Interview, Job, LLMUsage, Resume
from jobprep.deps import CurrentUser, DbSession

router = APIRouter(tags=["data"])


class DeleteAllIn(BaseModel):
    confirm: str


def _add_dir(zf: zipfile.ZipFile, folder: Path, arcroot: str) -> None:
    if not folder.is_dir():
        return
    for path in sorted(folder.rglob("*")):
        if path.is_file():
            zf.write(path, f"{arcroot}/{path.relative_to(folder).as_posix()}")


@router.get("/api/data/export")
def export(request: Request, background: BackgroundTasks) -> FileResponse:
    """A zip with a consistent copy of the database plus personas, resumes and recordings."""
    settings = request.app.state.settings
    tmp = Path(tempfile.mkdtemp(prefix="jobprep-export-"))
    background.add_task(shutil.rmtree, tmp, ignore_errors=True)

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
    ids = list(db.scalars(select(Interview.id).where(Interview.user_id == user.id)))
    db.execute(delete(LLMUsage))
    db.execute(delete(Interview).where(Interview.user_id == user.id))
    db.execute(delete(Job).where(Job.user_id == user.id))  # personas cascade
    db.execute(delete(Resume).where(Resume.user_id == user.id))
    db.commit()
    s = request.app.state.settings
    for iv_id in ids:
        _remove_recordings(request, iv_id)
    for folder in (s.personas_dir, s.resumes_dir):
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True, exist_ok=True)
