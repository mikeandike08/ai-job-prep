"""App configuration and per-OS data paths (vault: Decisions/ADR-005 SQLite.md)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from platformdirs import user_data_path
from pydantic_settings import BaseSettings, SettingsConfigDict

APP_NAME = "AIJobPrep"


def default_data_dir() -> Path:
    # macOS: ~/Library/Application Support/AIJobPrep
    # Windows: %APPDATA%\AIJobPrep (roaming)
    return user_data_path(APP_NAME, appauthor=False, roaming=True)


class Settings(BaseSettings):
    """Process-level settings. User preferences live in the `settings` table instead."""

    model_config = SettingsConfigDict(env_prefix="JOBPREP_", env_file=".env", extra="ignore")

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
        return f"sqlite:///{self.db_path.as_posix()}"

    @property
    def personas_dir(self) -> Path:
        return self.data_dir / "personas"

    @property
    def recordings_dir(self) -> Path:
        return self.data_dir / "recordings"

    @property
    def resumes_dir(self) -> Path:
        return self.data_dir / "resumes"

    def ensure_dirs(self) -> None:
        for d in (self.data_dir, self.personas_dir, self.recordings_dir, self.resumes_dir):
            d.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
