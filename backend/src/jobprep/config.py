"""App configuration and per-OS data paths (vault: Decisions/ADR-005 SQLite.md)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from platformdirs import user_data_path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

APP_NAME = "AIJobPrep"


def default_data_dir() -> Path:
    # macOS: ~/Library/Application Support/AIJobPrep
    # Windows: %APPDATA%\AIJobPrep (roaming)
    return user_data_path(APP_NAME, appauthor=False, roaming=True)


class Settings(BaseSettings):
    """Process-level settings. User preferences live in the `settings` table instead."""

    model_config = SettingsConfigDict(
        env_prefix="JOBPREP_", env_file=".env", extra="ignore", populate_by_name=True
    )

    data_dir: Path = default_data_dir()
    host: str = "127.0.0.1"
    port: int = 8000
    # Frontend dev server origin(s) allowed by CORS.
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    # Extra host names to accept besides localhost/127.0.0.1/::1 (DNS-rebinding protection).
    # Only add names you control, e.g. when deliberately exposing the app on your LAN.
    allowed_hosts: list[str] = []
    # Keychain service name; tests override it so they never touch the real key.
    keyring_service: str = "ai-job-prep"
    # Dev only: answer every LLM task with canned output (no key, no model). See demo_provider.
    demo_llm: bool = False
    ollama_url: str = "http://127.0.0.1:11434"
    # Use an already-running Kokoro (e.g. Docker) instead of the managed install.
    kokoro_url: str | None = None
    whisper_model: str = "small.en"
    # Serve the built frontend from here (desktop app and Docker). Unset in dev (Vite serves it).
    static_dir: Path | None = None
    # Path to the uv binary (the desktop app bundles one); falls back to `uv` on PATH.
    uv_path: str | None = None
    # Set by the desktop launcher: lets it ask the server to shut down cleanly.
    shutdown_token: str | None = None
    # Set by the desktop launcher: exit if this process disappears (force-quit, crash).
    parent_pid: int | None = None
    # "keyring" (OS keychain; default) or "file" (Docker: <data>/secrets.json, mode 600).
    secrets_backend: Literal["keyring", "file"] = "keyring"

    # Postgres for hosted deployments with more than one server (vault: ADR-012), e.g.
    # postgres://user:pass@host:5432/jobprep. Unset: SQLite in the data folder.
    database_url_override: str | None = Field(default=None, alias="JOBPREP_DATABASE_URL")

    # Where uploaded files (resumes) are kept: "local" (the data folder) or "s3" (any
    # S3-compatible bucket: AWS S3, Cloudflare R2, Fly Tigris, MinIO). Credentials come from
    # the standard AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY environment variables.
    storage_backend: Literal["local", "s3"] = "local"
    s3_bucket: str | None = None
    s3_endpoint_url: str | None = (
        None  # unset for AWS; e.g. https://<account>.r2.cloudflarestorage.com
    )
    s3_region: str | None = None
    s3_prefix: str = ""  # e.g. "prod/" to share a bucket

    # ---- hosted mode (vault: Decisions/ADR-011 Hosted Mode.md) ----
    # "local": one implicit user, localhost only (desktop app, Docker on your machine).
    # "hosted": accounts with sign-in; each user brings their own API key.
    mode: Literal["local", "hosted"] = "local"
    # Hosted only, required: encrypts users' API keys. Keep it secret and stable (rotating it
    # makes stored keys unreadable, and users must paste them again). 32+ random characters.
    secret_key: str | None = None
    # Hosted only: allow new accounts (turn off for invite-only or to stop sign-ups).
    signup_open: bool = True
    session_days: int = 30
    # Hosted only: send the session cookie over HTTPS only. Turn off only for local testing.
    cookie_secure: bool = True

    @property
    def hosted(self) -> bool:
        return self.mode == "hosted"

    @property
    def kokoro_dir(self) -> Path:
        return self.data_dir / "services" / "kokoro-fastapi"

    @property
    def whisper_dir(self) -> Path:
        return self.data_dir / "models" / "whisper"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "jobprep.db"

    @property
    def database_url(self) -> str:
        """SQLite in the data folder unless JOBPREP_DATABASE_URL says otherwise."""
        if self.database_url_override:
            return normalize_database_url(self.database_url_override)
        return f"sqlite:///{self.db_path.as_posix()}"

    @property
    def uses_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def personas_dir(self) -> Path:
        return self.data_dir / "personas"

    @property
    def persona_export_dir(self) -> Path | None:
        """Where interviewer notes are also written as .md files (local mode only; hosted
        keeps them in the database so users' files never share a folder)."""
        return None if self.hosted else self.personas_dir

    @property
    def recordings_dir(self) -> Path:
        return self.data_dir / "recordings"

    @property
    def resumes_dir(self) -> Path:
        return self.data_dir / "resumes"

    def ensure_dirs(self) -> None:
        for d in (self.data_dir, self.personas_dir, self.recordings_dir, self.resumes_dir):
            d.mkdir(parents=True, exist_ok=True)


def normalize_database_url(url: str) -> str:
    """Hosting providers hand out postgres://...; SQLAlchemy wants a driver name."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
