"""Jobs (JD and/or company) and their interviewer personas. Issues #8, #10, #11."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from jobprep.db.models import Job, Persona, User, UserSettings
from jobprep.deps import CurrentUser, DbSession, Providers
from jobprep.llm.routing import ProviderFactory
from jobprep.personas import extract_sources, load_base
from jobprep.services.personas import REUSE_RESEARCH_DAYS, build_persona, description_hash
from jobprep.services.usage import record_usage

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


class JobIn(BaseModel):
    company: str | None = Field(default=None, max_length=255)
    role_title: str | None = Field(default=None, max_length=255)
    description: str | None = Field(default=None, max_length=50_000)

    @model_validator(mode="after")
    def need_something(self) -> JobIn:
        for f in ("company", "role_title", "description"):
            v = getattr(self, f)
            setattr(self, f, v.strip() or None if v else None)
        if not (self.company or self.description):
            raise ValueError("Enter a company, a job description, or both.")
        return self


class JobOut(BaseModel):
    id: str
    company: str | None
    role_title: str | None
    description: str | None
    created_at: datetime
    has_persona: bool


class PersonaOut(BaseModel):
    id: str
    job_id: str
    content_md: str
    research_sources: list[str]
    provider: str
    model: str
    user_edited: bool
    created_at: datetime


class PersonaEdit(BaseModel):
    content_md: str = Field(min_length=20, max_length=50_000)


def _latest_persona(db: Session, job_id: str) -> Persona | None:
    return db.scalars(
        select(Persona).where(Persona.job_id == job_id).order_by(Persona.created_at.desc())
    ).first()


def _job_out(db: Session, j: Job) -> JobOut:
    return JobOut(
        id=j.id,
        company=j.company,
        role_title=j.role_title,
        description=j.description,
        created_at=j.created_at,
        has_persona=_latest_persona(db, j.id) is not None,
    )


def _persona_out(p: Persona) -> PersonaOut:
    return PersonaOut(
        id=p.id,
        job_id=p.job_id,
        content_md=p.content_md,
        research_sources=p.research_sources or [],
        provider=p.provider,
        model=p.model,
        user_edited=p.user_edited,
        created_at=p.created_at,
    )


def _owned_job(db: Session, user: User, job_id: str) -> Job:
    job = db.get(Job, job_id)
    if job is None or job.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Job not found.")
    return job


@router.post("", status_code=status.HTTP_201_CREATED)
def create_job(body: JobIn, db: DbSession, user: CurrentUser) -> JobOut:
    job = Job(user_id=user.id, **body.model_dump())
    job.description_hash = description_hash(job)
    existing = db.scalars(
        select(Job).where(Job.user_id == user.id, Job.description_hash == job.description_hash)
    ).first()
    if existing:  # same JD again: reuse it (and its cached persona)
        return _job_out(db, existing)
    db.add(job)
    db.commit()
    return _job_out(db, job)


@router.get("")
def list_jobs(db: DbSession, user: CurrentUser) -> list[JobOut]:
    jobs = db.scalars(
        select(Job).where(Job.user_id == user.id).order_by(Job.created_at.desc())
    ).all()
    return [_job_out(db, j) for j in jobs]


@router.get("/{job_id}")
def get_job(job_id: str, db: DbSession, user: CurrentUser) -> JobOut:
    return _job_out(db, _owned_job(db, user, job_id))


@router.get("/{job_id}/persona")
def get_persona(job_id: str, db: DbSession, user: CurrentUser) -> PersonaOut | None:
    _owned_job(db, user, job_id)
    p = _latest_persona(db, job_id)
    return _persona_out(p) if p else None


async def ensure_persona(
    db: Session, user: User, job: Job, providers: ProviderFactory, *, export_dir=None
) -> Persona:
    """Return the cached persona for a job, building it if missing."""
    existing = _latest_persona(db, job.id)
    if existing:
        return existing
    settings_row = db.get(UserSettings, user.id)
    provider, tm = providers.for_task(
        "persona_build", settings_row.task_models if settings_row else None
    )
    earlier = _recent_company_research(db, user, job)
    built = await build_persona(
        provider, tm, job, earlier_notes=earlier.content_md if earlier else None
    )
    _, base_version = load_base()
    p = Persona(
        job_id=job.id,
        base_version=base_version,
        content_md=built.content_md,
        research_sources=built.sources,
        provider=provider.name,
        model=built.model,
    )
    db.add(p)
    record_usage(
        db,
        user_id=user.id,
        task="persona_build",
        provider=provider.name,
        model=built.model,
        usage=built.usage,
        cost_usd=built.cost_usd,
    )
    db.commit()
    if export_dir is not None:
        _export(export_dir, job, p)
    return p


def _recent_company_research(db: Session, user: User, job: Job) -> Persona | None:
    """This user's newest web-researched notes for the same company (another job), if recent.
    Reusing them skips the web search, which is most of research's cost."""
    company = (job.company or "").strip().lower()
    if not company:
        return None
    since = datetime.now(UTC) - timedelta(days=REUSE_RESEARCH_DAYS)
    rows = db.scalars(
        select(Persona)
        .join(Job, Persona.job_id == Job.id)
        .where(
            Job.user_id == user.id,
            Job.id != job.id,
            func.lower(func.trim(Job.company)) == company,
        )
        .order_by(Persona.created_at.desc())
    )
    for p in rows:
        made = p.created_at if p.created_at.tzinfo else p.created_at.replace(tzinfo=UTC)
        if made < since:
            break  # newest first: the rest are older still
        if p.research_sources:  # only notes that came from real research
            return p
    return None


def _export(export_dir, job: Job, p: Persona) -> None:
    """Also write the persona as a readable .md in the app-data folder."""
    words: list[str] = []
    for part in (job.company, job.role_title):
        words += "".join(c if c.isalnum() else " " for c in (part or "")).split()
    slug = "-".join(words).lower()
    (export_dir / f"{slug or 'job'}-{job.id[:8]}.md").write_text(p.content_md, encoding="utf-8")


@router.post("/{job_id}/persona")
async def build(
    job_id: str, request: Request, db: DbSession, user: CurrentUser, providers: Providers
) -> PersonaOut:
    job = _owned_job(db, user, job_id)
    p = await ensure_persona(
        db, user, job, providers, export_dir=request.app.state.settings.persona_export_dir
    )
    return _persona_out(p)


@router.put("/{job_id}/persona")
def edit_persona(
    job_id: str, body: PersonaEdit, request: Request, db: DbSession, user: CurrentUser
) -> PersonaOut:
    job = _owned_job(db, user, job_id)
    p = _latest_persona(db, job_id)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="No interviewer built yet.")
    p.content_md = body.content_md
    p.research_sources = extract_sources(body.content_md) or p.research_sources
    p.user_edited = True
    db.commit()
    if request.app.state.settings.persona_export_dir is not None:
        _export(request.app.state.settings.persona_export_dir, job, p)
    return _persona_out(p)
