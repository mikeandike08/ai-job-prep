"""Interviews: setup, plan, and the live text interview over WebSocket. Issues #12–#16.

WebSocket protocol (`/api/interviews/{id}/ws`), JSON messages:

client -> server
  {"type": "start"}                 begin (plans first if needed); no-op if already live
  {"type": "answer", "text": "...", "code"?, "run"?, "diagram"?}  candidate's turn
  {"type": "end"}                   end the interview now

server -> client
  {"type": "history", "interview": {...}, "turns": [...]}   on connect
  {"type": "status", "message": "..."}                      e.g. "Planning the interview…"
  {"type": "interviewer", "name": "Sam"}                    once planned (for the call tile)
  {"type": "delta", "text": "..."}                          interviewer text as it streams
  {"type": "sentence", "text": "..."}                       completed sentence (for TTS later)
  {"type": "turn", "turn": {...}, "clock": {...}}           interviewer turn saved
  {"type": "ended", "reason": "user" | "time"}
  {"type": "error", "message": "..."}                       safe to show to the user
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from jobprep.api.jobs import _owned_job, ensure_persona
from jobprep.coding.problems import (
    ProblemStyle,
    choose_problem,
    coding_note,
    pick_classic,
)
from jobprep.coding.spec import interviewer_view, public_view
from jobprep.db.models import (
    Interview,
    InterviewTurn,
    Job,
    Persona,
    Report,
    Resume,
    User,
    UserSettings,
)
from jobprep.deps import CurrentUser, DbSession, Providers, providers_for, resolve_user
from jobprep.design.diagram import sanitize as sanitize_diagram
from jobprep.design.problems import design_note
from jobprep.design.problems import from_generated as design_from_generated
from jobprep.design.problems import interviewer_view as design_interviewer_view
from jobprep.design.problems import pick_classic as pick_design
from jobprep.design.problems import public_view as design_public_view
from jobprep.llm import ChatRequest, Done, LLMError, Sentence, TextDelta
from jobprep.llm.routing import ProviderFactory
from jobprep.services.interviews import (
    CODE_LANGUAGES,
    LENGTHS,
    MAX_CODE_CHARS,
    PRIVATE_PROBLEM_KEY,
    Difficulty,
    InterviewPlan,
    InterviewType,
    PastInterview,
    app_note,
    asked_questions,
    build_messages,
    build_system,
    clock_for,
    has_coding,
    has_design,
    history_note,
    latest_code,
    latest_diagram,
    make_plan,
)
from jobprep.services.resumes import profile_for_prompt
from jobprep.services.usage import record_usage

router = APIRouter(prefix="/api/interviews", tags=["interviews"])

MAX_ANSWER_CHARS = 8000
# First run downloads ~12 MB of Python runtime, so allow time.
VERIFY_TIMEOUT_S = 150


class InterviewIn(BaseModel):
    job_id: str
    type: InterviewType
    difficulty: Difficulty
    planned_minutes: int = Field(description="15, 30, 45 or 60")
    record_audio: bool = False
    include_coding: bool = False
    problem_style: ProblemStyle = "mix"


class TurnOut(BaseModel):
    seq: int
    speaker: str
    text: str
    created_at: datetime
    code_snapshot: str | None = None
    code_language: str | None = None
    diagram: list[dict[str, Any]] | None = None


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
    # The interviewer's first name (they say it in their greeting), for the call tile.
    interviewer_name: str | None = None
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
        interviewer_name=((iv.plan or {}).get("interviewer_first_name") or None),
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
        diagram=t.diagram,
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
    if body.type in ("coding", "system_design") and body.planned_minutes < 30:
        kind = "Coding" if body.type == "coding" else "System design"
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, f"{kind} interviews need at least 30 minutes."
        )
    job = _owned_job(db, user, body.job_id)
    persona = await ensure_persona(
        db, user, job, providers, export_dir=request.app.state.settings.persona_export_dir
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
        problem_style=body.problem_style,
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

    async def start(self, can_verify: bool = False) -> None:
        if self.iv.status != "setup":
            return
        persona_md, resume = self._context()
        if not self.iv.plan:
            await self.send("status", message="Planning your interview…")
            provider, tm = self.providers.for_task("interview_plan", self.task_models)
            style, note = None, None
            if has_coding(self.iv):
                style = self._effective_style()
                job = self.db.get(Job, self.iv.job_id) if self.iv.job_id else None
                note = coding_note(
                    style,
                    self.iv.difficulty,
                    self._used_problem_ids(),
                    job.company if job else None,
                )
            elif has_design(self.iv):
                style = self._effective_style()
                job = self.db.get(Job, self.iv.job_id) if self.iv.job_id else None
                note = design_note(
                    style,
                    self.iv.difficulty,
                    self._used_problem_ids(),
                    job.company if job else None,
                )
            history = history_note(self._past_interviews())
            plan = await make_plan(provider, tm, self.iv, persona_md, resume, note, history)
            self.iv.plan = {**plan.value.model_dump(), "problem_style": style}
            if has_design(self.iv):
                self._set_design(style, plan.value)
            elif style == "classic":
                self._set_classic(plan.value.classic_problem_id)
            elif style:
                self._set_problem(plan.value.coding_problem)
                if can_verify and self.iv.problem and self.iv.problem["source"] == "generated":
                    await self._verify_generated()
            record_usage(
                self.db,
                user_id=self.iv.user_id,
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
        name = (self.iv.plan or {}).get("interviewer_first_name")
        if name:  # the call tile shows the interviewer's name from the first word
            await self.send("interviewer", name=name)
        if self.iv.problem:
            await self.send("problem", problem=self.iv.problem)
        await self.interviewer_turn()

    async def answer(
        self,
        text: str,
        audio_ref: str | None = None,
        code: object = None,
        run: object = None,
        diagram: object = None,
    ) -> None:
        text = text.strip()[:MAX_ANSWER_CHARS]
        turns = _turns(self.db, self.iv.id)
        language, snapshot = self._code_update(code, turns)
        run_result = self._run_result(run)
        board = self._diagram_update(diagram, turns)
        if self.iv.status != "live" or not (
            text or snapshot is not None or run_result or board is not None
        ):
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
                run_result=run_result,
                diagram=board,
            )
        )
        self.db.commit()
        await self.interviewer_turn()
        if clock.phase == "time_up":
            await self.end("time")

    async def _verify_generated(self) -> None:
        """Ask the browser sandbox to run the reference solution against every test.
        Swap to a bank problem if it fails, times out, or the sandbox can't run."""
        private = (self.iv.plan or {})[PRIVATE_PROBLEM_KEY]
        await self.send("status", message="Checking the coding problem…")
        await self.send(
            "verify",
            language="python",
            code=private["reference_solution_python"],
            function=private["signature"]["name"],
            compare=private["compare"],
            tests=[{"args": t["args"], "expected": t["expected"]} for t in private["tests"]],
        )
        result: dict[str, Any] | None = None
        try:
            async with asyncio.timeout(VERIFY_TIMEOUT_S):
                while result is None:
                    msg = await self.ws.receive_json()
                    if isinstance(msg, dict) and msg.get("type") == "verify_result":
                        result = msg
        except TimeoutError:
            result = {"passed": 0, "total": len(private["tests"]), "error": "timed out"}
        passed, total = result.get("passed"), result.get("total")
        if isinstance(passed, int) and passed == total == len(private["tests"]):
            plan = dict(self.iv.plan or {})
            plan[PRIVATE_PROBLEM_KEY] = {**private, "verified": True}
            self.iv.plan = plan
            self.iv.problem = {**(self.iv.problem or {}), "verified": True}
            return
        reason = f"reference solution failed verification ({passed}/{total})"
        if result.get("error"):
            reason += f": {str(result['error'])[:200]}"
        self._set_problem(None, reason=reason)

    def _previous_problems(self) -> list[dict[str, Any]]:
        """Problems of the same kind (coding or design) from earlier interviews, newest first."""
        kind = "design" if has_design(self.iv) else "coding"
        rows = self.db.scalars(
            select(Interview.problem)
            .where(Interview.user_id == self.iv.user_id, Interview.id != self.iv.id)
            .order_by(Interview.created_at.desc())
        )
        return [p for p in rows if p and p.get("kind", "coding") == kind]

    def _used_problem_ids(self) -> set[str]:
        return {p["id"] for p in self._previous_problems() if p.get("id")}

    def _effective_style(self) -> str:
        """Mix alternates: after a tailored problem comes a classic one, and vice versa."""
        if self.iv.problem_style in ("tailored", "classic"):
            return self.iv.problem_style
        previous = self._previous_problems()
        if previous and previous[0].get("source") == "bank":
            return "tailored"
        return "classic"

    def _past_interviews(self, per_kind: int = 3) -> list[PastInterview]:
        """This user's newest earlier interviews for the same job, then others at the same
        company (up to `per_kind` each), with what was asked and what went badly."""
        job = self.db.get(Job, self.iv.job_id) if self.iv.job_id else None
        company = (job.company or "").strip().lower() if job else ""
        rows = self.db.scalars(
            select(Interview)
            .where(Interview.user_id == self.iv.user_id, Interview.id != self.iv.id)
            .order_by(Interview.created_at.desc())
            .limit(50)
        )
        picked: dict[str, list[tuple[Interview, str]]] = {"same job": [], "same company": []}
        for other in rows:
            if self.iv.job_id and other.job_id == self.iv.job_id:
                kind = "same job"
            else:
                other_job = self.db.get(Job, other.job_id) if other.job_id else None
                other_company = (other_job.company or "").strip().lower() if other_job else ""
                if not company or other_company != company:
                    continue
                kind = "same company"
            if len(picked[kind]) < per_kind:
                picked[kind].append((other, kind))
        out = []
        for other, kind in picked["same job"] + picked["same company"]:
            questions = asked_questions(_turns(self.db, other.id))
            if not questions:
                continue  # never really started
            report = self.db.scalars(
                select(Report)
                .where(Report.interview_id == other.id)
                .order_by(Report.created_at.desc())
            ).first()
            weak = [str(i.get("title", "")) for i in (report.improvements if report else [])]
            out.append(
                PastInterview(
                    label=f"{kind}, {other.created_at:%Y-%m-%d}, {other.type}",
                    focus=list((other.plan or {}).get("focus_competencies") or []),
                    questions=questions,
                    weak_areas=[w for w in weak if w],
                )
            )
        return out

    def _set_design(self, style: str, plan: InterviewPlan) -> None:
        """The tailored prompt if usable, else the planner's classic pick, else a random one."""
        chosen = None
        if style == "tailored":
            chosen = design_from_generated(plan.design_problem, f"sdgen-{self.iv.id[:8]}")
        if chosen is None:
            chosen = pick_design(
                plan.classic_design_id, self.iv.difficulty, self._used_problem_ids(), self.iv.id
            )
        stored = dict(self.iv.plan or {})
        stored["design_problem"] = design_interviewer_view(chosen)
        stored["classic_design_id"] = chosen.id if chosen.source == "bank" else None
        self.iv.plan = stored
        self.iv.problem = design_public_view(chosen)

    def _diagram_update(
        self, diagram: object, turns: list[InterviewTurn]
    ) -> list[dict[str, Any]] | None:
        """Validated whiteboard elements, only if they changed since the last snapshot."""
        if not has_design(self.iv) or diagram is None:
            return None
        elements = sanitize_diagram(diagram)
        if elements is None:
            return None
        previous = latest_diagram(turns)
        if elements == (previous or []) or (not elements and previous is None):
            return None
        return elements

    def _set_classic(self, chosen_id: str | None) -> None:
        problem = pick_classic(chosen_id, self.iv.difficulty, self._used_problem_ids(), self.iv.id)
        self._store_problem(problem, None if chosen_id == problem.id else "planner pick invalid")

    def _set_problem(self, generated, reason: str | None = None) -> None:
        """Validated generated problem, or a curated one; split into public/private views."""
        problem, fallback_reason = choose_problem(
            generated,
            difficulty=self.iv.difficulty,
            interview_id=self.iv.id,
            used_ids=self._used_problem_ids(),
        )
        self._store_problem(problem, reason or fallback_reason)

    def _store_problem(self, problem, reason: str | None) -> None:
        plan = dict(self.iv.plan or {})
        plan["coding_problem"] = interviewer_view(problem)
        plan[PRIVATE_PROBLEM_KEY] = problem.model_dump()
        if reason:
            plan["coding_problem_fallback"] = reason
        self.iv.plan = plan
        self.iv.problem = public_view(problem)

    def _run_result(self, run: object) -> dict[str, Any] | None:
        """Validate a test-run summary from the browser sandbox."""
        if not has_coding(self.iv) or not isinstance(run, dict):
            return None
        passed, total, language = run.get("passed"), run.get("total"), run.get("language")
        if not (isinstance(passed, int) and isinstance(total, int) and 0 <= passed <= total <= 200):
            return None
        if language not in ("python", "javascript", "typescript"):
            return None
        failures = []
        for f in (run.get("failures") or [])[:3]:
            if isinstance(f, dict):
                failures.append(
                    {k: str(f.get(k, ""))[:300] for k in ("input", "expected", "got", "error")}
                )
        return {"language": language, "passed": passed, "total": total, "failures": failures}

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
            user_id=self.iv.user_id,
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


class TestsOut(BaseModel):
    function: str
    compare: str
    params: list[str]
    tests: list[dict[str, Any]]


@router.get("/{iv_id}/tests")
def get_tests(iv_id: str, db: DbSession, user: CurrentUser) -> TestsOut:
    """All tests (incl. hidden) for the in-browser runner. Only once the interview has begun."""
    iv = _owned(db, user, iv_id)
    private = (iv.plan or {}).get(PRIVATE_PROBLEM_KEY)
    if not private or iv.status == "setup":
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="No tests for this interview.")
    return TestsOut(
        function=private["signature"]["name"],
        compare=private["compare"],
        params=[p["name"] for p in private["signature"]["params"]],
        tests=[
            {"args": t["args"], "expected": t["expected"], "visible": t["visible"]}
            for t in private["tests"]
        ],
    )


@router.websocket("/{iv_id}/ws")
async def interview_ws(ws: WebSocket, iv_id: str) -> None:
    await ws.accept()
    app = ws.app
    with app.state.db.session_factory() as db:
        user = resolve_user(ws, db)
        iv = db.get(Interview, iv_id)
        if user is None or iv is None or iv.user_id != user.id:
            # Same answer for "not yours" and "doesn't exist".
            await ws.send_json({"type": "error", "message": "Interview not found."})
            await ws.close(code=1008)
            return
        session = _Session(ws, db, iv, providers_for(ws, db, user))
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
                        await session.start(can_verify=bool(msg.get("can_verify")))
                    elif kind == "answer":
                        ref = msg.get("audio_ref")
                        await session.answer(
                            str(msg.get("text", "")),
                            ref if isinstance(ref, str) else None,
                            msg.get("code"),
                            msg.get("run"),
                            msg.get("diagram"),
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
