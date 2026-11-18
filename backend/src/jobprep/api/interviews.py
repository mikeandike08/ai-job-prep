"""Interviews: setup, plan, and the live text interview over WebSocket. Issues #12–#16.

WebSocket protocol (`/api/interviews/{id}/ws`), JSON messages:

client -> server
  {"type": "start"}                 begin (plans first if needed); no-op if already live
  {"type": "answer", "text": "..."} candidate's turn
  {"type": "end"}                   end the interview now

server -> client
  {"type": "history", "interview": {...}, "turns": [...]}   on connect
  {"type": "status", "message": "..."}                      e.g. "Planning the interview…"
  {"type": "delta", "text": "..."}                          interviewer text as it streams
  {"type": "sentence", "text": "..."}                       completed sentence (for TTS later)
  {"type": "turn", "turn": {...}, "clock": {...}}           interviewer turn saved
  {"type": "ended", "reason": "user" | "time"}
  {"type": "error", "message": "..."}                       safe to show to the user
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from jobprep.api.jobs import _owned_job, ensure_persona
from jobprep.coding.problems import choose_problem
from jobprep.coding.spec import interviewer_view, public_view
from jobprep.db.models import Interview, InterviewTurn, Persona, Resume, User, UserSettings
from jobprep.deps import CurrentUser, DbSession, Providers
from jobprep.llm import ChatRequest, Done, LLMError, Sentence, TextDelta
from jobprep.llm.routing import ProviderFactory
from jobprep.services.interviews import (
    CODE_LANGUAGES,
    LENGTHS,
    MAX_CODE_CHARS,
    PRIVATE_PROBLEM_KEY,
    Difficulty,
    InterviewType,
    app_note,
    build_messages,
    build_system,
    clock_for,
    has_coding,
    latest_code,
    make_plan,
)
from jobprep.services.resumes import profile_for_prompt
from jobprep.services.usage import record_usage

router = APIRouter(prefix="/api/interviews", tags=["interviews"])

MAX_ANSWER_CHARS = 8000


class InterviewIn(BaseModel):
    job_id: str
    type: InterviewType
    difficulty: Difficulty
    planned_minutes: int = Field(description="15, 30, 45 or 60")
    record_audio: bool = False
    include_coding: bool = False


class TurnOut(BaseModel):
    seq: int
    speaker: str
    text: str
    created_at: datetime
    code_snapshot: str | None = None
    code_language: str | None = None


class InterviewOut(BaseModel):
    id: str
    job_id: str | None
    company: str | None
    role_title: str | None
    type: str
    difficulty: str
    planned_minutes: int
    status: str
    record_audio: bool
    include_coding: bool = False
    problem: dict[str, Any] | None = None
    cost_usd: float
    report_score: float | None = None
    report_partial: bool | None = None
    started_at: datetime | None
    ended_at: datetime | None
    created_at: datetime


class InterviewDetail(InterviewOut):
    turns: list[TurnOut]


def _out(db: Session, iv: Interview) -> InterviewOut:
    from jobprep.db.models import Job, Report

    job = db.get(Job, iv.job_id) if iv.job_id else None
    report = db.scalars(
        select(Report).where(Report.interview_id == iv.id).order_by(Report.created_at.desc())
    ).first()
    return InterviewOut(
        report_score=report.overall_score if report else None,
        report_partial=report.partial if report else None,
        id=iv.id,
        job_id=iv.job_id,
        company=job.company if job else None,
        role_title=job.role_title if job else None,
        type=iv.type,
        difficulty=iv.difficulty,
        planned_minutes=iv.planned_minutes,
        status=iv.status,
        record_audio=iv.record_audio,
        include_coding=has_coding(iv),
        problem=iv.problem,
        cost_usd=iv.cost_usd,
        started_at=iv.started_at,
        ended_at=iv.ended_at,
        created_at=iv.created_at,
    )


def _turns(db: Session, iv_id: str) -> list[InterviewTurn]:
    return list(
        db.scalars(
            select(InterviewTurn)
            .where(InterviewTurn.interview_id == iv_id)
            .order_by(InterviewTurn.seq)
        )
    )


def _turn_out(t: InterviewTurn) -> TurnOut:
    return TurnOut(
        seq=t.seq,
        speaker=t.speaker,
        text=t.text,
        created_at=t.created_at,
        code_snapshot=t.code_snapshot,
        code_language=t.code_language,
    )


def _owned(db: Session, user: User, iv_id: str) -> Interview:
    iv = db.get(Interview, iv_id)
    if iv is None or iv.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Interview not found.")
    return iv


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_interview(
    body: InterviewIn, request: Request, db: DbSession, user: CurrentUser, providers: Providers
) -> InterviewOut:
    if body.planned_minutes not in LENGTHS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Length must be 15/30/45/60.")
    if body.include_coding and body.type not in ("technical", "both"):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "A coding problem can be added to technical or mixed interviews.",
        )
    if body.type == "coding" and body.planned_minutes < 30:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Coding interviews need at least 30 minutes."
        )
    job = _owned_job(db, user, body.job_id)
    persona = await ensure_persona(
        db, user, job, providers, export_dir=request.app.state.settings.personas_dir
    )
    resume = db.scalars(select(Resume).where(Resume.user_id == user.id, Resume.is_active)).first()
    iv = Interview(
        user_id=user.id,
        job_id=job.id,
        resume_id=resume.id if resume else None,
        persona_id=persona.id,
        type=body.type,
        difficulty=body.difficulty,
        planned_minutes=body.planned_minutes,
        record_audio=body.record_audio,
        include_coding=body.include_coding or body.type == "coding",
        status="setup",
    )
    db.add(iv)
    db.commit()
    return _out(db, iv)


@router.get("")
def list_interviews(db: DbSession, user: CurrentUser) -> list[InterviewOut]:
    rows = db.scalars(
        select(Interview).where(Interview.user_id == user.id).order_by(Interview.created_at.desc())
    )
    return [_out(db, iv) for iv in rows]


@router.get("/{iv_id}")
def get_interview(iv_id: str, db: DbSession, user: CurrentUser) -> InterviewDetail:
    iv = _owned(db, user, iv_id)
    return InterviewDetail(
        **_out(db, iv).model_dump(), turns=[_turn_out(t) for t in _turns(db, iv.id)]
    )


# ---- live interview -------------------------------------------------------------


class _Session:
    """One WebSocket connection driving one interview."""

    def __init__(self, ws: WebSocket, db: Session, iv: Interview, providers: ProviderFactory):
        self.ws, self.db, self.iv, self.providers = ws, db, iv, providers
        self.user = db.get(User, iv.user_id)
        row = db.get(UserSettings, iv.user_id)
        self.task_models = row.task_models if row else None

    async def send(self, type_: str, **payload: Any) -> None:
        await self.ws.send_json({"type": type_, **payload})

    def _context(self) -> tuple[str | None, str]:
        persona = self.db.get(Persona, self.iv.persona_id) if self.iv.persona_id else None
        resume = self.db.get(Resume, self.iv.resume_id) if self.iv.resume_id else None
        resume_text = profile_for_prompt(
            resume.parsed_profile if resume else None, resume.extracted_text if resume else None
        )
        return (persona.content_md if persona else None), resume_text

    def _clock_json(self) -> dict[str, Any]:
        c = clock_for(self.iv)
        return {"used_min": c.used_min, "planned_min": c.planned_min, "phase": c.phase}

    async def start(self) -> None:
        if self.iv.status != "setup":
            return
        persona_md, resume = self._context()
        if not self.iv.plan:
            await self.send("status", message="Planning your interview…")
            provider, tm = self.providers.for_task("interview_plan", self.task_models)
            plan = await make_plan(provider, tm, self.iv, persona_md, resume)
            self.iv.plan = plan.value.model_dump()
            if has_coding(self.iv):
                self._set_problem(plan.value.coding_problem)
            record_usage(
                self.db,
                task="interview_plan",
                provider=provider.name,
                model=plan.model,
                usage=plan.usage,
                cost_usd=plan.cost_usd,
                interview_id=self.iv.id,
            )
        self.iv.status = "live"
        self.iv.started_at = datetime.now(UTC)
        self.db.commit()
        if self.iv.problem:
            await self.send("problem", problem=self.iv.problem)
        await self.interviewer_turn()

    async def answer(self, text: str, audio_ref: str | None = None, code: object = None) -> None:
        text = text.strip()[:MAX_ANSWER_CHARS]
        turns = _turns(self.db, self.iv.id)
        language, snapshot = self._code_update(code, turns)
        if self.iv.status != "live" or not (text or snapshot is not None):
            return
        if turns and turns[-1].speaker == "candidate":
            await self.send("error", message="The interviewer is still responding.")
            return
        clock = clock_for(self.iv)
        self.db.add(
            InterviewTurn(
                interview_id=self.iv.id,
                seq=len(turns),
                speaker="candidate",
                text=text,
                app_note=app_note(clock),
                audio_path=self._audio_path(audio_ref),
                code_snapshot=snapshot,
                code_language=language if snapshot is not None else None,
            )
        )
        self.db.commit()
        await self.interviewer_turn()
        if clock.phase == "time_up":
            await self.end("time")

    def _set_problem(self, generated) -> None:
        """Validated generated problem, or a curated one; split into public/private views."""
        used = {
            (p or {}).get("id")
            for p in self.db.scalars(
                select(Interview.problem).where(
                    Interview.user_id == self.iv.user_id, Interview.id != self.iv.id
                )
            )
        }
        problem, fallback_reason = choose_problem(
            generated,
            difficulty=self.iv.difficulty,
            interview_id=self.iv.id,
            used_ids={u for u in used if u},
        )
        plan = dict(self.iv.plan or {})
        plan["coding_problem"] = interviewer_view(problem)
        plan[PRIVATE_PROBLEM_KEY] = problem.model_dump()
        if fallback_reason:
            plan["coding_problem_fallback"] = fallback_reason
        self.iv.plan = plan
        self.iv.problem = public_view(problem)

    def _code_update(
        self, code: object, turns: list[InterviewTurn]
    ) -> tuple[str | None, str | None]:
        """Validate the editor payload; return (language, code) only if it changed."""
        if not has_coding(self.iv) or not isinstance(code, dict):
            return None, None
        language = code.get("language")
        content = code.get("content")
        if language not in CODE_LANGUAGES or not isinstance(content, str):
            return None, None
        content = content[:MAX_CODE_CHARS].rstrip()
        prev_lang, prev_code = latest_code(turns)
        if (language, content) == (prev_lang, prev_code) or (not content and prev_code is None):
            return None, None
        return language, content

    def _audio_path(self, audio_ref: str | None) -> str | None:
        """Only accept a bare file name that exists in this interview's recordings folder."""
        if not audio_ref or not self.iv.record_audio or "/" in audio_ref or "\\" in audio_ref:
            return None
        path = self.ws.app.state.settings.recordings_dir / self.iv.id / audio_ref
        return str(path) if path.is_file() else None

    async def interviewer_turn(self) -> None:
        provider, tm = self.providers.for_task("interviewer_turn", self.task_models)
        persona_md, resume = self._context()
        turns = _turns(self.db, self.iv.id)
        req = ChatRequest(
            model=tm.model,
            effort=tm.effort,
            max_tokens=4000,
            system=build_system(self.iv, persona_md, resume),
            messages=build_messages(self.iv, turns),
        )
        chunks: list[str] = []
        done: Done | None = None
        async for event in provider.stream_chat(req):
            if isinstance(event, TextDelta):
                chunks.append(event.text)
                await self.send("delta", text=event.text)
            elif isinstance(event, Sentence):
                await self.send("sentence", text=event.text)
            elif isinstance(event, Done):
                done = event
        assert done is not None
        if done.stop_reason == "refusal":
            raise LLMError("refusal", user_message="The interviewer couldn't respond to that.")
        turn = InterviewTurn(
            interview_id=self.iv.id,
            seq=len(turns),
            speaker="interviewer",
            text="".join(chunks).strip(),
        )
        self.db.add(turn)
        record_usage(
            self.db,
            task="interviewer_turn",
            provider=provider.name,
            model=done.model,
            usage=done.usage,
            cost_usd=done.cost_usd,
            interview_id=self.iv.id,
        )
        self.iv.provider, self.iv.model = provider.name, done.model
        self.db.commit()
        await self.send("turn", turn=_turn_out(turn).model_dump(mode="json"),
                        clock=self._clock_json())  # fmt: skip

    async def end(self, reason: str) -> None:
        if self.iv.status in ("completed", "abandoned"):
            return
        self.iv.status = "completed" if self.iv.started_at else "abandoned"
        self.iv.ended_at = datetime.now(UTC)
        self.db.commit()
        await self.send("ended", reason=reason)


@router.websocket("/{iv_id}/ws")
async def interview_ws(ws: WebSocket, iv_id: str) -> None:
    await ws.accept()
    app = ws.app
    with app.state.db.session_factory() as db:
        iv = db.get(Interview, iv_id)
        if iv is None:
            await ws.send_json({"type": "error", "message": "Interview not found."})
            await ws.close()
            return
        session = _Session(ws, db, iv, app.state.providers)
        await session.send(
            "history",
            interview=_out(db, iv).model_dump(mode="json"),
            turns=[_turn_out(t).model_dump(mode="json") for t in _turns(db, iv.id)],
            clock=session._clock_json() if iv.started_at else None,
        )
        try:
            while True:
                msg = await ws.receive_json()
                kind = msg.get("type") if isinstance(msg, dict) else None
                try:
                    db.refresh(iv)  # pick up changes made elsewhere (e.g. another tab)
                    if kind == "start":
                        await session.start()
                    elif kind == "answer":
                        ref = msg.get("audio_ref")
                        await session.answer(
                            str(msg.get("text", "")),
                            ref if isinstance(ref, str) else None,
                            msg.get("code"),
                        )
                    elif kind == "end":
                        await session.end("user")
                    else:
                        await session.send("error", message="Unknown message.")
                except LLMError as e:
                    db.rollback()
                    await session.send("error", message=e.user_message)
        except WebSocketDisconnect:
            return
