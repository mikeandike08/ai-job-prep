"""FastAPI app factory and dev entry point."""

from __future__ import annotations

import asyncio
import logging
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from jobprep import __version__
from jobprep.api import auth as auth_api
from jobprep.api import (
    data,
    health,
    interviews,
    jobs,
    local_models,
    reports,
    resumes,
    runtime,
    usage,
    voice,
)
from jobprep.api import settings as settings_api
from jobprep.auth import RateLimiter, make_cipher
from jobprep.config import APP_NAME, Settings, default_data_dir, get_settings
from jobprep.db.base import Database
from jobprep.db.migrate import DatabaseTooNewError, upgrade_to_head
from jobprep.deps import KeyValidator, ensure_default_user
from jobprep.lifecycle import watch_parent
from jobprep.llm.base import LLMError
from jobprep.llm.routing import ProviderFactory
from jobprep.llm.types import HealthStatus
from jobprep.secrets import FileStore, KeyringStore, SecretStore
from jobprep.security import LocalOnlyMiddleware
from jobprep.storage import make_storage
from jobprep.voice.kokoro import KokoroService
from jobprep.voice.stt import WhisperTranscriber

log = logging.getLogger("jobprep")


def _log_to_stderr() -> None:
    """Uvicorn only sets up its own loggers: without this, the app's INFO lines (data dir,
    speech timings) never reach backend.log."""
    if not log.handlers:
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(logging.Formatter("%(levelname)s:     %(name)s: %(message)s"))
        log.addHandler(handler)
        log.setLevel(logging.INFO)


async def validate_anthropic_key(key: str) -> HealthStatus:
    from jobprep.llm.anthropic_provider import AnthropicProvider

    return await AnthropicProvider(key).check_ready()


def check_hosted_settings(settings: Settings) -> None:
    """Refuse to start a hosted server that would be unsafe."""
    problems = []
    if not settings.secret_key or len(settings.secret_key) < 32:
        problems.append("JOBPREP_SECRET_KEY must be set to 32+ random characters")
    if not settings.allowed_hosts:
        problems.append("JOBPREP_ALLOWED_HOSTS must list your public host name(s)")
    if settings.shutdown_token:
        problems.append("JOBPREP_SHUTDOWN_TOKEN is for the desktop app only")
    if problems:
        raise RuntimeError("Hosted mode is misconfigured: " + "; ".join(problems))


async def _warm_up_stt(stt) -> None:
    try:
        await asyncio.to_thread(stt.warm_up)
    except Exception:  # the first answer will load it instead
        log.exception("couldn't preload speech recognition")


async def _start_voice(kokoro) -> None:
    try:
        await kokoro.ensure_running()
    except Exception:  # the interview room starts it (and shows any error) instead
        log.exception("couldn't start the voice service")


def create_app(
    settings: Settings | None = None,
    *,
    secrets: SecretStore | None = None,
    key_validator: KeyValidator | None = None,
) -> FastAPI:
    _log_to_stderr()
    settings = settings or get_settings()
    if settings.hosted:
        check_hosted_settings(settings)
    if secrets is None:
        secrets = (
            FileStore(settings.data_dir / "secrets.json")
            if settings.secrets_backend == "file"
            else KeyringStore(settings.keyring_service)
        )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        settings.ensure_dirs()
        try:
            upgrade_to_head(settings.database_url)
        except DatabaseTooNewError as e:
            # One line the desktop launcher looks for and shows in its window.
            print(f"JOBPREP_FATAL: {e}", file=sys.stderr, flush=True)
            raise
        db = Database(settings.database_url)
        if not settings.hosted:
            ensure_default_user(db)  # hosted: users sign up instead
        app.state.db = db
        log.info("data dir: %s", settings.data_dir)
        stt = app.state.stt
        if not settings.hosted and hasattr(stt, "warm_up") and stt.is_downloaded():
            # In the background: the app is usable straight away.
            app.state.stt_warmup = asyncio.create_task(_warm_up_stt(stt))
        kokoro = app.state.kokoro
        voice_start = None
        if not settings.hosted and not kokoro.external and kokoro.installed:
            # Kokoro takes ~8 s to start: begin now rather than when an interview opens,
            # so the first question is spoken without that wait.
            voice_start = asyncio.create_task(_start_voice(kokoro))
        watcher = None
        if settings.parent_pid:

            def _exit() -> None:
                server = getattr(app.state, "server", None)
                if server is not None:
                    server.should_exit = True  # graceful: this lifespan then stops Kokoro

            watcher = asyncio.create_task(watch_parent(settings.parent_pid, _exit))
        yield
        if watcher:
            watcher.cancel()
        if voice_start:
            voice_start.cancel()
        await app.state.kokoro.stop()
        db.dispose()

    app = FastAPI(title="AI Job Prep", version=__version__, lifespan=lifespan)
    app.state.settings = settings
    app.state.storage = make_storage(settings)
    app.state.secrets = secrets
    app.state.providers = ProviderFactory(secrets, ollama_url=settings.ollama_url)
    if settings.demo_llm:
        from jobprep.llm.demo_provider import DemoProvider

        log.warning("JOBPREP_DEMO_LLM is on: all LLM tasks return canned demo output")
        app.state.providers.register("anthropic", DemoProvider())
    app.state.key_validator = key_validator or validate_anthropic_key
    if settings.hosted:
        assert settings.secret_key
        app.state.cipher = make_cipher(settings.secret_key)
    app.state.login_limiter = RateLimiter("login", limit=10, window=15 * 60)
    app.state.signup_limiter = RateLimiter("signup", limit=5, window=60 * 60)
    app.state.kokoro = KokoroService(
        settings.kokoro_dir, external_url=settings.kokoro_url, uv=settings.uv_path
    )
    app.state.stt = WhisperTranscriber(settings.whisper_dir, settings.whisper_model)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    # Added last so it runs first: reject foreign Host/Origin before anything else.
    app.add_middleware(
        LocalOnlyMiddleware,
        extra_hosts=settings.allowed_hosts,
        extra_origins=settings.cors_origins,
        hsts=settings.hosted and settings.cookie_secure,
    )

    @app.exception_handler(LLMError)
    async def _llm_error(_: Request, exc: LLMError) -> JSONResponse:
        log.warning("LLM error: %s", exc)
        return JSONResponse(status_code=502, content={"detail": exc.user_message})

    app.include_router(health.router)
    app.include_router(auth_api.router)
    app.include_router(settings_api.router)
    app.include_router(resumes.router)
    app.include_router(jobs.router)
    app.include_router(interviews.router)
    app.include_router(local_models.router)
    app.include_router(reports.router)
    app.include_router(voice.router)
    app.include_router(data.router)
    app.include_router(usage.router)
    app.include_router(runtime.router)

    if settings.shutdown_token:
        import secrets as _secrets

        from fastapi import Header, HTTPException

        @app.post("/api/system/shutdown", include_in_schema=False)
        async def shutdown(x_shutdown_token: str = Header(default="")) -> dict[str, bool]:
            if not _secrets.compare_digest(x_shutdown_token, settings.shutdown_token or ""):
                raise HTTPException(403)
            server = getattr(app.state, "server", None)
            if server is not None:
                server.should_exit = True  # graceful: lifespan stops Kokoro
            return {"ok": True}

    if settings.static_dir and (settings.static_dir / "index.html").is_file():
        mount_frontend(app, settings.static_dir)
    return app


def mount_frontend(app: FastAPI, static_dir: Path) -> None:
    """Serve the built single-page app; unknown non-API paths return index.html."""
    from fastapi.responses import FileResponse
    from fastapi.staticfiles import StaticFiles

    index = static_dir / "index.html"
    app.mount("/assets", StaticFiles(directory=static_dir / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str) -> FileResponse:
        if path.startswith("api/"):
            from fastapi import HTTPException

            raise HTTPException(404)
        candidate = (static_dir / path).resolve()
        if path and candidate.is_file() and static_dir.resolve() in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(index)


def run() -> None:
    """`uv run jobprep`: start the dev server (auto-reload).

    Uses its own data folder (AIJobPrep-dev) unless JOBPREP_DATA_DIR is set, so a dev build
    never migrates the installed app's database ahead of it (that broke v0.2.0 on launch)."""
    import os

    import uvicorn

    if "JOBPREP_DATA_DIR" not in os.environ:
        os.environ["JOBPREP_DATA_DIR"] = str(default_data_dir().with_name(APP_NAME + "-dev"))
        get_settings.cache_clear()
    s = get_settings()
    print(f"Dev data folder: {s.data_dir}", flush=True)
    uvicorn.run("jobprep.main:create_app", factory=True, host=s.host, port=s.port, reload=True)


def serve() -> None:
    """`jobprep-serve`: production server for the desktop app and Docker (no reload)."""
    import argparse

    import uvicorn

    s = get_settings()
    parser = argparse.ArgumentParser(prog="jobprep-serve")
    parser.add_argument("--host", default=s.host)
    parser.add_argument("--port", type=int, default=s.port)
    args = parser.parse_args()
    app = create_app()
    config = uvicorn.Config(
        app,
        host=args.host,
        port=args.port,
        log_level="info",
        # Hosted: behind the platform's proxy, so trust X-Forwarded-For for client IPs
        # (sign-in rate limits). The app port must not be reachable directly.
        proxy_headers=s.hosted,
        forwarded_allow_ips="*" if s.hosted else None,
    )
    server = uvicorn.Server(config)
    app.state.server = server
    server.run()
