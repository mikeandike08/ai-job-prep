"""Reports and progress. Issues #17-#20 (vault: Systems/Scoring and Reports.md)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from jobprep.api.interviews import _owned, _turns
from jobprep.db.models import Interview, Job, Persona, Report, Resume, UserSettings
from jobprep.deps import CurrentUser, DbSession, Providers
from jobprep.grading.grader import (
    MIN_CANDIDATE_TURNS,
    candidate_turns,
    grade,
    normalise_scores,
    overall_from,
)
from jobprep.grading.rubric import rubric_version
from jobprep.services.interviews import has_coding, latest_code, latest_diagram
from jobprep.services.resumes import profile_for_prompt
from jobprep.services.usage import record_usage

router = APIRouter(tags=["reports"])

# Ending before this share of the planned time counts as a partial interview.
PARTIAL_THRESHOLD = 0.6


class ReportOut(BaseModel):
    id: str
    interview_id: str
    rubric_version: str
    overall_score: float
    scores: dict[str, Any]
    strengths: list[Any]
    improvements: list[Any]
    summary: str
    question_notes: list[Any]
    next_focus: list[str]
    final_code: dict[str, str] | None = None
    final_diagram: list[dict[str, Any]] | None = None
    provider: str
    model: str
    partial: bool
    created_at: datetime


class ProgressPoint(BaseModel):
    interview_id: str
    date: datetime
    company: str | None
    role_title: str | None
    type: str
    difficulty: str
    overall_score: float
    scores: dict[str, int | None]
    grader: str
    rubric_version: str
    partial: bool


def _out(r: Report) -> ReportOut:
    d = r.details or {}
    return ReportOut(
        id=r.id,
        interview_id=r.interview_id,
        rubric_version=r.rubric_version,
        overall_score=r.overall_score,
        scores=r.scores,
        strengths=r.strengths,
        improvements=r.improvements,
        summary=r.summary_md,
        question_notes=d.get("question_notes", []),
        next_focus=d.get("next_focus", []),
        final_code=d.get("final_code"),
        final_diagram=d.get("final_diagram"),
        provider=r.provider,
        model=r.model,
        partial=r.partial,
        created_at=r.created_at,
    )


def latest_report(db: Session, interview_id: str) -> Report | None:
    return db.scalars(
        select(Report).where(Report.interview_id == interview_id).order_by(Report.created_at.desc())
    ).first()


def _final_code(turns) -> dict[str, str] | None:
    language, code = latest_code(turns)
    return {"language": language or "text", "code": code} if code else None


def is_partial(iv: Interview) -> bool:
    if not iv.started_at:
        return True
    start = iv.started_at if iv.started_at.tzinfo else iv.started_at.replace(tzinfo=UTC)
    end = iv.ended_at or datetime.now(UTC)
    end = end if end.tzinfo else end.replace(tzinfo=UTC)
    used_min = (end - start).total_seconds() / 60
    return used_min < iv.planned_minutes * PARTIAL_THRESHOLD


@router.get("/api/interviews/{iv_id}/report")
def get_report(iv_id: str, db: DbSession, user: CurrentUser) -> ReportOut | None:
    _owned(db, user, iv_id)
    r = latest_report(db, iv_id)
    return _out(r) if r else None


@router.post("/api/interviews/{iv_id}/report")
async def create_report(
    iv_id: str, db: DbSession, user: CurrentUser, providers: Providers, regenerate: bool = False
) -> ReportOut:
    iv = _owned(db, user, iv_id)
    existing = latest_report(db, iv_id)
    if existing and not regenerate:
        return _out(existing)
    if iv.status not in ("completed", "abandoned"):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Finish the interview first.")
    turns = _turns(db, iv.id)
    if candidate_turns(turns) < MIN_CANDIDATE_TURNS:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="This interview is too short to grade: answer at least two questions.",
        )

    persona = db.get(Persona, iv.persona_id) if iv.persona_id else None
    resume = db.get(Resume, iv.resume_id) if iv.resume_id else None
    row = db.get(UserSettings, user.id)
    provider, tm = providers.for_task("grade_report", row.task_models if row else None)
    result = await grade(
        provider,
        tm,
        iv,
        turns,
        persona.content_md if persona else None,
        profile_for_prompt(
            resume.parsed_profile if resume else None, resume.extracted_text if resume else None
        ),
    )
    out = result.value
    coding = has_coding(iv)
    scores = normalise_scores(out, iv.type, coding)
    overall = overall_from(scores, iv.type, coding)
    if overall is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="The grader couldn't assess any rubric area. Try regenerating the report.",
        )
    report = Report(
        interview_id=iv.id,
        rubric_version=rubric_version(iv.type, coding),
        overall_score=overall,
        scores=scores,
        strengths=[s.model_dump() for s in out.strengths],
        improvements=[i.model_dump() for i in out.improvements],
        summary_md=out.summary,
        details={
            "question_notes": [q.model_dump() for q in out.question_notes],
            "next_focus": out.next_focus,
            "type": iv.type,
            "difficulty": iv.difficulty,
            "final_code": _final_code(turns),
            "final_diagram": latest_diagram(turns),
        },
        provider=provider.name,
        model=result.model,
        partial=is_partial(iv),
    )
    db.add(report)
    record_usage(
        db,
        user_id=user.id,
        task="grade_report",
        provider=provider.name,
        model=result.model,
        usage=result.usage,
        cost_usd=result.cost_usd,
        interview_id=iv.id,
    )
    db.commit()
    return _out(report)


@router.get("/api/progress")
def progress(db: DbSession, user: CurrentUser) -> list[ProgressPoint]:
    """One point per graded interview (latest report), oldest first."""
    rows = db.scalars(
        select(Interview).where(Interview.user_id == user.id).order_by(Interview.created_at)
    )
    points: list[ProgressPoint] = []
    for iv in rows:
        r = latest_report(db, iv.id)
        if r is None:
            continue
        job = db.get(Job, iv.job_id) if iv.job_id else None
        points.append(
            ProgressPoint(
                interview_id=iv.id,
                date=iv.ended_at or iv.created_at,
                company=job.company if job else None,
                role_title=job.role_title if job else None,
                type=iv.type,
                difficulty=iv.difficulty,
                overall_score=r.overall_score,
                scores={k: v.get("score") for k, v in r.scores.items()},
                grader=f"{r.provider}:{r.model}",
                rubric_version=r.rubric_version,
                partial=r.partial,
            )
        )
    return points
