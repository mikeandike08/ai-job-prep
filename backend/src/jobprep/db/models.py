"""ORM models. Mirrors vault: Systems/Data Model.md.

Only portable column types: String/Text/Integer/Float/Boolean/DateTime/JSON.
Every user-owned row has `user_id` so multi-user later is cheap.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from jobprep.db.base import Base, IdMixin, utcnow


def _created() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


def _user_fk() -> Mapped[str]:
    return mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)


class User(IdMixin, Base):
    __tablename__ = "users"
    name: Mapped[str] = mapped_column(String(200), default="Me")
    # Hosted mode only (local mode has one user with neither).
    email: Mapped[str | None] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = _created()


class AuthSession(IdMixin, Base):
    """A signed-in browser (hosted mode). Only a SHA-256 of the cookie token is stored."""

    __tablename__ = "auth_sessions"
    user_id: Mapped[str] = _user_fk()
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _created()


class AuthAttempt(IdMixin, Base):
    """Sign-in and sign-up attempts, for rate limits shared by every server. The key
    (ip + email) is stored only as a SHA-256."""

    __tablename__ = "auth_attempts"
    key_hash: Mapped[str] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )


class UserSecret(IdMixin, Base):
    """A user's own API key (hosted mode), encrypted with the server's secret key."""

    __tablename__ = "user_secrets"
    user_id: Mapped[str] = _user_fk()
    name: Mapped[str] = mapped_column(String(64))
    ciphertext: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = _created()


class Resume(IdMixin, Base):
    __tablename__ = "resumes"
    user_id: Mapped[str] = _user_fk()
    file_name: Mapped[str] = mapped_column(String(255))
    file_path: Mapped[str] = mapped_column(String(1024))
    extracted_text: Mapped[str | None] = mapped_column(Text)
    parsed_profile: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = _created()


class Job(IdMixin, Base):
    __tablename__ = "jobs"
    user_id: Mapped[str] = _user_fk()
    company: Mapped[str | None] = mapped_column(String(255))
    role_title: Mapped[str | None] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    description_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = _created()


class Persona(IdMixin, Base):
    __tablename__ = "personas"
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    base_version: Mapped[str] = mapped_column(String(32))
    content_md: Mapped[str] = mapped_column(Text)
    research_sources: Mapped[list[str] | None] = mapped_column(JSON)
    provider: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(String(100))
    user_edited: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = _created()


class Interview(IdMixin, Base):
    __tablename__ = "interviews"
    user_id: Mapped[str] = _user_fk()
    job_id: Mapped[str | None] = mapped_column(ForeignKey("jobs.id", ondelete="SET NULL"))
    resume_id: Mapped[str | None] = mapped_column(ForeignKey("resumes.id", ondelete="SET NULL"))
    persona_id: Mapped[str | None] = mapped_column(ForeignKey("personas.id", ondelete="SET NULL"))
    # behavioral | technical | both | coding | system_design
    type: Mapped[str] = mapped_column(String(16))
    difficulty: Mapped[str] = mapped_column(String(16))  # easy | medium | hard
    planned_minutes: Mapped[int] = mapped_column(Integer)  # 15 | 30 | 45 | 60
    status: Mapped[str] = mapped_column(String(16), default="setup")
    record_audio: Mapped[bool] = mapped_column(Boolean, default=False)
    plan: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    # Coding: a problem section on technical/both, or the whole "coding" type.
    include_coding: Mapped[bool] = mapped_column(Boolean, default=False)
    # mix | tailored | classic (classic = a well-known LeetCode-style problem from the bank)
    problem_style: Mapped[str] = mapped_column(String(16), default="mix")
    problem: Mapped[dict[str, Any] | None] = mapped_column(JSON)  # what the candidate sees
    provider: Mapped[str | None] = mapped_column(String(32))
    model: Mapped[str | None] = mapped_column(String(100))
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _created()


class InterviewTurn(IdMixin, Base):
    __tablename__ = "interview_turns"
    interview_id: Mapped[str] = mapped_column(
        ForeignKey("interviews.id", ondelete="CASCADE"), index=True
    )
    seq: Mapped[int] = mapped_column(Integer)
    speaker: Mapped[str] = mapped_column(String(16))  # interviewer | candidate
    text: Mapped[str] = mapped_column(Text)
    # Bracketed clock note sent ahead of a candidate turn; stored so history replays
    # byte-identically (prompt caching). Never shown to the user.
    app_note: Mapped[str | None] = mapped_column(String(500))
    audio_path: Mapped[str | None] = mapped_column(String(1024))
    # Editor contents sent with a candidate turn (only when changed since the last one).
    code_snapshot: Mapped[str | None] = mapped_column(Text)
    code_language: Mapped[str | None] = mapped_column(String(16))
    run_result: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    # Whiteboard elements (Excalidraw) sent with a candidate turn, only when changed.
    diagram: Mapped[list[Any] | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = _created()


class Report(IdMixin, Base):
    __tablename__ = "reports"
    interview_id: Mapped[str] = mapped_column(
        ForeignKey("interviews.id", ondelete="CASCADE"), index=True
    )
    rubric_version: Mapped[str] = mapped_column(String(16))
    overall_score: Mapped[float] = mapped_column(Float)
    scores: Mapped[dict[str, Any]] = mapped_column(JSON)
    strengths: Mapped[list[Any]] = mapped_column(JSON)
    improvements: Mapped[list[Any]] = mapped_column(JSON)
    summary_md: Mapped[str] = mapped_column(Text)
    # question_notes, next_focus, interview type/difficulty at grading time
    details: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    provider: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(String(100))
    partial: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = _created()


class LLMUsage(IdMixin, Base):
    __tablename__ = "llm_usage"
    # Nullable only for rows recorded before accounts (migration 0009 backfills them).
    user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    interview_id: Mapped[str | None] = mapped_column(
        ForeignKey("interviews.id", ondelete="SET NULL"), index=True
    )
    task: Mapped[str] = mapped_column(String(32))
    provider: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(String(100))
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cache_read_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cache_write_tokens: Mapped[int] = mapped_column(Integer, default=0)
    web_searches: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = _created()


class UserSettings(Base):
    __tablename__ = "settings"
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    voice: Mapped[str] = mapped_column(String(64), default="af_heart")
    speech_speed: Mapped[float] = mapped_column(Float, default=1.0)
    stt_mode: Mapped[str] = mapped_column(String(16), default="auto")  # auto | push_to_talk
    record_audio_default: Mapped[bool] = mapped_column(Boolean, default=False)
    # Put each voice answer in the composer to edit before it's sent.
    review_transcript: Mapped[bool] = mapped_column(Boolean, default=False)
    monthly_budget_usd: Mapped[float | None] = mapped_column(Float)
    # {task: {"provider": ..., "model": ..., "effort": ...}} - see jobprep.llm.routing
    task_models: Mapped[dict[str, Any] | None] = mapped_column(JSON)
