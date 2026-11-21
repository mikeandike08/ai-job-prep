"""Voice: TTS service management, speech, voice settings, and answer transcription. M3."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Literal

from fastapi import APIRouter, Form, HTTPException, Request, Response, UploadFile, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from jobprep.api.interviews import _owned
from jobprep.db.base import new_id
from jobprep.db.models import Persona, Resume, UserSettings
from jobprep.deps import CurrentUser, DbSession, LocalOnly
from jobprep.voice.kokoro import KokoroService, VoiceServiceError
from jobprep.voice.stt import Transcriber, vocabulary_prompt

router = APIRouter(tags=["voice"])

MAX_AUDIO_BYTES = 15 * 1024 * 1024
AUDIO_TYPES = {"audio/webm": ".webm", "audio/ogg": ".ogg", "audio/mp4": ".m4a", "audio/wav": ".wav",
               "audio/mpeg": ".mp3"}  # fmt: skip


class VoiceStatus(BaseModel):
    tts_installed: bool
    tts_running: bool
    tts_managed: bool
    tts_detail: str
    stt_downloaded: bool
    stt_model: str


class VoiceSettings(BaseModel):
    voice: str = Field(default="af_heart", max_length=64, pattern=r"^[\w-]+$")
    speech_speed: float = Field(default=1.0, ge=0.5, le=2.0)
    stt_mode: Literal["auto", "push_to_talk"] = "auto"
    record_audio_default: bool = False
    review_transcript: bool = False


class SpeakIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    voice: str | None = Field(default=None, max_length=64, pattern=r"^[\w-]+$")
    speed: float | None = Field(default=None, ge=0.5, le=2.0)


class TranscriptOut(BaseModel):
    text: str
    audio_ref: str | None = None


def _kokoro(request: Request) -> KokoroService:
    return request.app.state.kokoro


def _stt(request: Request) -> Transcriber:
    return request.app.state.stt


def _voice_error(e: VoiceServiceError) -> HTTPException:
    return HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=e.user_message)


@router.get("/api/voice/status")
async def voice_status(request: Request) -> VoiceStatus:
    if request.app.state.settings.hosted:
        # The hosted app doesn't run voice engines on the server (answers are typed for now).
        return VoiceStatus(tts_installed=False, tts_running=False, tts_managed=False,
                           tts_detail="Not available on the hosted app.",
                           stt_downloaded=False, stt_model="")  # fmt: skip
    k = await _kokoro(request).status()
    stt = _stt(request)
    return VoiceStatus(
        tts_installed=k.installed,
        tts_running=k.running,
        tts_managed=k.managed,
        tts_detail=k.detail,
        stt_downloaded=stt.is_downloaded(),
        stt_model=getattr(stt, "model_name", "whisper"),
    )


@router.post("/api/voice/install", dependencies=[LocalOnly])
async def install(request: Request) -> StreamingResponse:
    """Install Kokoro + download the Whisper model, streaming progress as NDJSON."""
    kokoro, stt = _kokoro(request), _stt(request)

    async def gen() -> AsyncIterator[bytes]:
        def line(**obj) -> bytes:
            return (json.dumps(obj) + "\n").encode()

        try:
            if not kokoro.installed:
                async for msg in kokoro.install():
                    yield line(status=msg)
            if not stt.is_downloaded():
                yield line(status="Downloading the speech recognition model…")
                await asyncio.to_thread(stt.download)  # type: ignore[attr-defined]
            yield line(status="Starting the voice service…")
            await kokoro.ensure_running()
            yield line(status="done")
        except VoiceServiceError as e:
            yield line(error=e.user_message)

    return StreamingResponse(gen(), media_type="application/x-ndjson")


@router.post("/api/voice/start", dependencies=[LocalOnly])
async def start(request: Request) -> VoiceStatus:
    try:
        await _kokoro(request).ensure_running()
    except VoiceServiceError as e:
        raise _voice_error(e) from e
    return await voice_status(request)


@router.get("/api/voice/voices", dependencies=[LocalOnly])
async def voices(request: Request) -> list[dict[str, str | None]]:
    try:
        vs = await _kokoro(request).voices()
    except VoiceServiceError as e:
        raise _voice_error(e) from e
    rank = {"A": 0, "A-": 1, "B+": 2, "B": 3, "B-": 4}
    vs.sort(key=lambda v: (rank.get(v.grade or "", 9), v.id))
    return [{"id": v.id, "grade": v.grade} for v in vs]


@router.post("/api/voice/speak", dependencies=[LocalOnly])
async def speak(body: SpeakIn, request: Request, db: DbSession, user: CurrentUser) -> Response:
    row = db.get(UserSettings, user.id)
    voice = body.voice or (row.voice if row else "af_heart")
    speed = body.speed or (row.speech_speed if row else 1.0)
    try:
        audio = await _kokoro(request).speak(body.text, voice, speed)
    except VoiceServiceError as e:
        raise _voice_error(e) from e
    return Response(audio, media_type="audio/mpeg", headers={"Cache-Control": "no-store"})


@router.get("/api/settings/voice")
def get_voice_settings(db: DbSession, user: CurrentUser) -> VoiceSettings:
    row = db.get(UserSettings, user.id)
    assert row is not None
    return VoiceSettings(
        voice=row.voice,
        speech_speed=row.speech_speed,
        stt_mode=row.stt_mode,  # type: ignore[arg-type]
        record_audio_default=row.record_audio_default,
        review_transcript=row.review_transcript,
    )


@router.put("/api/settings/voice")
def set_voice_settings(body: VoiceSettings, db: DbSession, user: CurrentUser) -> VoiceSettings:
    row = db.get(UserSettings, user.id)
    assert row is not None
    row.voice, row.speech_speed = body.voice, body.speech_speed
    row.stt_mode, row.record_audio_default = body.stt_mode, body.record_audio_default
    row.review_transcript = body.review_transcript
    db.commit()
    return body


@router.post("/api/interviews/{iv_id}/transcribe", dependencies=[LocalOnly])
async def transcribe(
    iv_id: str,
    file: UploadFile,
    request: Request,
    db: DbSession,
    user: CurrentUser,
    save: bool = True,
    previous: str = Form(default="", max_length=2000),
) -> TranscriptOut:
    """Transcribe an answer, or (save=false) one piece of an answer still being spoken.
    `previous` is the text transcribed so far, given to Whisper as context."""
    iv = _owned(db, user, iv_id)
    data = await _read_audio(file)

    resume = db.get(Resume, iv.resume_id) if iv.resume_id else None
    persona = db.get(Persona, iv.persona_id) if iv.persona_id else None
    skills = (resume.parsed_profile or {}).get("skills", []) if resume else []
    prompt = vocabulary_prompt(skills, persona.content_md if persona else "")
    if previous.strip():
        # Whisper reads the end of the prompt most: keep the running text last.
        prompt = f"{prompt} {previous.strip()[-200:]}".strip()
    try:
        text = await _stt(request).transcribe(data, prompt)
    except Exception as e:  # decoding or model errors
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Couldn't understand that recording. Try again or type your answer.",
        ) from e

    audio_ref = _save_recording(request, iv, file, data) if save and iv.record_audio else None
    return TranscriptOut(text=text, audio_ref=audio_ref)


class RecordingOut(BaseModel):
    audio_ref: str | None


@router.post("/api/interviews/{iv_id}/recording", dependencies=[LocalOnly])
async def save_recording(
    iv_id: str, file: UploadFile, request: Request, db: DbSession, user: CurrentUser
) -> RecordingOut:
    """Keep a whole answer's recording (when the interview records audio). Its text came
    from transcribing the pieces as they were spoken."""
    iv = _owned(db, user, iv_id)
    data = await _read_audio(file)
    return RecordingOut(
        audio_ref=_save_recording(request, iv, file, data) if iv.record_audio else None
    )


async def _read_audio(file: UploadFile) -> bytes:
    data = await file.read()
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="No audio received.")
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, detail="That answer is too long.")
    return data


def _save_recording(request: Request, iv, file: UploadFile, data: bytes) -> str:
    ctype = (file.content_type or "audio/webm").split(";")[0]
    audio_ref = f"{new_id()}{AUDIO_TYPES.get(ctype, '.webm')}"
    folder = request.app.state.settings.recordings_dir / iv.id
    folder.mkdir(parents=True, exist_ok=True)
    (folder / audio_ref).write_bytes(data)
    return audio_ref
