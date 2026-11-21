"""Kokoro-FastAPI: install, run and talk to the local TTS service.

See vault: Decisions/ADR-007 Local Voice Services.md. Kokoro runs as a child process of the
backend on 127.0.0.1 only. A pre-existing Kokoro (e.g. Docker) can be used instead by setting
JOBPREP_KOKORO_URL; then we never install or start anything.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import shutil
import sys
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path

import httpx

log = logging.getLogger("jobprep.voice")

PINNED_TAG = "v0.10.0"
ARCHIVE_URL = f"https://codeload.github.com/remsky/Kokoro-FastAPI/zip/refs/tags/{PINNED_TAG}"
DEFAULT_PORT = 8880
STARTUP_TIMEOUT_S = 180


class VoiceServiceError(Exception):
    def __init__(self, detail: str, user_message: str | None = None) -> None:
        super().__init__(detail)
        self.user_message = user_message or detail


@dataclass(frozen=True)
class KokoroStatus:
    managed: bool  # False when an external Kokoro URL is configured
    installed: bool
    running: bool
    detail: str


@dataclass(frozen=True)
class Voice:
    id: str
    grade: str | None


class KokoroService:
    def __init__(
        self,
        install_dir: Path,
        *,
        external_url: str | None = None,
        port: int = DEFAULT_PORT,
        client: httpx.AsyncClient | None = None,
        uv: str | None = None,
    ) -> None:
        self.uv = uv or shutil.which("uv") or "uv"
        self.dir = install_dir
        self.external = external_url.rstrip("/") if external_url else None
        self.url = self.external or f"http://127.0.0.1:{port}"
        self.port = port
        self._client = client or httpx.AsyncClient(timeout=httpx.Timeout(60, connect=2))
        self._proc: asyncio.subprocess.Process | None = None
        self._lock = asyncio.Lock()

    # ---- install --------------------------------------------------------------

    @property
    def installed(self) -> bool:
        if self.external:
            return True
        model = self.dir / "api" / "src" / "models" / "v1_0" / "kokoro-v1_0.pth"
        return (self.dir / ".venv").is_dir() and model.is_file()

    def uv_available(self) -> bool:
        return shutil.which(self.uv) is not None or os.path.isfile(self.uv)

    async def _download_source(self) -> None:
        """Fetch the pinned release as a zip (no git needed) and unpack it into self.dir."""
        import io
        import zipfile

        async with httpx.AsyncClient(timeout=120, follow_redirects=True) as http:
            r = await http.get(ARCHIVE_URL)
            r.raise_for_status()
        tmp = self.dir.with_name(self.dir.name + ".partial")
        shutil.rmtree(tmp, ignore_errors=True)
        with zipfile.ZipFile(io.BytesIO(r.content)) as zf:
            zf.extractall(tmp)
        (top,) = [p for p in tmp.iterdir() if p.is_dir()]  # Kokoro-FastAPI-0.10.0/
        shutil.rmtree(self.dir, ignore_errors=True)
        top.rename(self.dir)
        shutil.rmtree(tmp, ignore_errors=True)

    async def install(self) -> AsyncIterator[str]:
        """Clone the pinned release, install deps (English only), fetch the model."""
        if self.external:
            yield "Using an external Kokoro service; nothing to install."
            return
        if not self.uv_available():
            raise VoiceServiceError("uv missing", "Voice setup needs uv, which wasn't found.")
        self.dir.parent.mkdir(parents=True, exist_ok=True)
        if not (self.dir / "pyproject.toml").is_file():
            yield f"Downloading Kokoro {PINNED_TAG}…"
            try:
                await self._download_source()
            except (httpx.HTTPError, OSError, ValueError) as e:
                raise VoiceServiceError(str(e), "Couldn't download the voice engine.") from e
        steps: list[tuple[str, list[str], Path]] = [
            (
                "Installing speech engine (this can take a few minutes)…",
                # pyopenjtalk is Japanese-only and needs cmake to build; we only need English.
                [self.uv, "sync", "--extra", "cpu", "--python", "3.12",
                 "--no-install-package", "pyopenjtalk"],
                self.dir,
            ),
            (
                "Downloading the voice model…",
                [self.uv, "run", "--no-sync", "python", "docker/scripts/download_model.py",
                 "--output", "api/src/models/v1_0"],
                self.dir,
            ),
        ]  # fmt: skip
        for message, cmd, cwd in steps:
            yield message
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=cwd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
            )
            out, _ = await proc.communicate()
            if proc.returncode != 0:
                tail = out.decode(errors="replace")[-1500:]
                log.error("kokoro install step failed: %s\n%s", cmd, tail)
                raise VoiceServiceError(tail, f"Voice install failed at: {message}")
        yield "Voice installed."

    # ---- run ------------------------------------------------------------------

    def _env(self) -> dict[str, str]:
        env = dict(os.environ)
        root = str(self.dir)
        env.update(
            PYTHONPATH=os.pathsep.join([root, str(self.dir / "api")]),
            MODEL_DIR="src/models",
            VOICES_DIR="src/voices/v1_0",
            WEB_PLAYER_PATH=str(self.dir / "web"),
        )
        if sys.platform == "darwin":
            env.update(USE_GPU="true", DEVICE_TYPE="mps", PYTORCH_ENABLE_MPS_FALLBACK="1")
        else:
            env.update(USE_GPU="false")
        return env

    async def healthy(self) -> bool:
        try:
            r = await self._client.get(self.url + "/health", timeout=2)
            return r.status_code == 200
        except httpx.HTTPError:
            return False

    async def status(self) -> KokoroStatus:
        running = await self.healthy()
        if running:
            detail = "Voice is ready."
        elif not self.installed:
            detail = "Voice isn't installed yet."
        elif self._proc and self._proc.returncode is None:
            detail = "Voice is starting…"
        else:
            detail = "Voice is installed but not running."
        return KokoroStatus(self.external is None, self.installed, running, detail)

    async def ensure_running(self) -> None:
        """Start Kokoro if needed and wait until it answers /health."""
        async with self._lock:
            if await self.healthy():
                return
            if self.external:
                raise VoiceServiceError(
                    "external kokoro down", f"Can't reach the voice service at {self.url}."
                )
            if not self.installed:
                raise VoiceServiceError("not installed", "Install voice in Settings first.")
            if self._proc is None or self._proc.returncode is not None:
                log.info("starting kokoro on port %s", self.port)
                self._proc = await asyncio.create_subprocess_exec(
                    self.uv, "run", "--no-sync", "uvicorn", "api.src.main:app",
                    "--host", "127.0.0.1", "--port", str(self.port),
                    cwd=self.dir,
                    env=self._env(),
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.DEVNULL,
                )  # fmt: skip
            for _ in range(STARTUP_TIMEOUT_S * 2):
                if await self.healthy():
                    return
                if self._proc.returncode is not None:
                    raise VoiceServiceError("kokoro exited", "The voice service failed to start.")
                await asyncio.sleep(0.5)
            raise VoiceServiceError("kokoro timeout", "The voice service took too long to start.")

    async def stop(self) -> None:
        proc, self._proc = self._proc, None
        if proc and proc.returncode is None:
            proc.terminate()
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(proc.wait(), timeout=10)
            if proc.returncode is None:
                proc.kill()

    # ---- API ------------------------------------------------------------------

    async def voices(self) -> list[Voice]:
        await self.ensure_running()
        r = await self._client.get(self.url + "/v1/audio/voices")
        r.raise_for_status()
        raw = r.json()
        items = raw.get("voices", raw) if isinstance(raw, dict) else raw
        out: list[Voice] = []
        for v in items:
            vid = v["id"] if isinstance(v, dict) else str(v)
            if vid[:1] in ("a", "b"):  # American / British English
                out.append(Voice(vid, v.get("overall_grade") if isinstance(v, dict) else None))
        return out

    async def speak(self, text: str, voice: str, speed: float = 1.0) -> bytes:
        await self.ensure_running()
        try:
            r = await self._client.post(
                self.url + "/v1/audio/speech",
                json={
                    "model": "kokoro",
                    "input": text,
                    "voice": voice,
                    "speed": speed,
                    # WAV, not MP3: MP3 encoding was over half of Kokoro's time per
                    # sentence (measured 1.1 s vs 0.46 s for a long one), and the audio
                    # only travels over localhost.
                    "response_format": "wav",
                },
            )
        except httpx.HTTPError as e:
            raise VoiceServiceError(str(e), "The voice service didn't respond.") from e
        if r.status_code >= 400:
            raise VoiceServiceError(r.text[:300], "The voice service couldn't speak that.")
        return r.content
