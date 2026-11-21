"""Speech-to-text with faster-whisper, in-process (ADR-004, amended).

The model loads lazily on first use and transcription runs in a worker thread so the event
loop stays free. A vocabulary hint built from the resume and job notes fixes tech terms
(Whisper heard "Redis" as "Riddies" without one).
"""

from __future__ import annotations

import asyncio
import io
import logging
import re
import threading
import time
from pathlib import Path
from typing import Protocol

log = logging.getLogger("jobprep.stt")

DEFAULT_MODEL = "small.en"
MAX_PROMPT_CHARS = 600
# Long hints dilute the bias (measured): keep the candidate's own terms first, few in total.
MAX_TERMS = 25


class Transcriber(Protocol):
    def is_downloaded(self) -> bool: ...
    async def transcribe(self, audio: bytes, prompt: str | None = None) -> str: ...


class WhisperTranscriber:
    def __init__(self, models_dir: Path, model: str = DEFAULT_MODEL) -> None:
        self.models_dir = models_dir
        self.model_name = model
        self._model = None
        self._lock = threading.Lock()

    def is_downloaded(self) -> bool:
        repo = self.models_dir / f"models--Systran--faster-whisper-{self.model_name}"
        return any(repo.glob("snapshots/*/model.bin"))

    def _load(self):
        with self._lock:
            if self._model is None:
                from faster_whisper import WhisperModel

                self.models_dir.mkdir(parents=True, exist_ok=True)
                self._model = WhisperModel(
                    self.model_name,
                    device="auto",
                    compute_type="int8",
                    download_root=str(self.models_dir),
                )
            return self._model

    def download(self) -> None:
        self._load()

    def warm_up(self) -> None:
        """Load the model and run it once on silence, so the first real answer doesn't pay
        for loading (about 1 s here, much more on slower PCs)."""
        import numpy as np  # comes with faster-whisper

        started = time.perf_counter()
        model = self._load()
        silence = np.zeros(16000, dtype=np.float32)
        list(model.transcribe(silence, beam_size=1, without_timestamps=True)[0])
        log.info("speech recognition ready in %.1f s", time.perf_counter() - started)

    def _run(self, audio: bytes, prompt: str | None) -> str:
        model = self._load()
        started = time.perf_counter()
        segments, info = model.transcribe(
            io.BytesIO(audio),
            beam_size=1,
            vad_filter=True,
            initial_prompt=prompt or None,
            condition_on_previous_text=False,
        )
        text = " ".join(s.text.strip() for s in segments).strip()
        # Timing in backend.log, so slow machines can be diagnosed from the log alone.
        log.info(
            "transcribed %.1f s of audio in %.1f s (%d KB)",
            info.duration,
            time.perf_counter() - started,
            len(audio) // 1024,
        )
        return text

    async def transcribe(self, audio: bytes, prompt: str | None = None) -> str:
        return await asyncio.to_thread(self._run, audio, prompt)


_TERM = re.compile(r"\b[A-Za-z][A-Za-z0-9.+#/-]{1,30}\b")
_COMMON = {
    "about", "the", "and", "for", "with", "what", "this", "that", "their", "they", "role",
    "company", "likely", "values", "technical", "focus", "areas", "behavioral", "question",
    "themes", "things", "avoid", "sources", "none", "build", "built", "team", "teams", "senior",
    "junior", "engineer", "engineering", "software", "experience", "candidate", "interview",
}  # fmt: skip


# Common SWE terms Whisper tends to mishear; appended after the candidate's own terms.
BASE_TERMS = (
    "Redis", "Kafka", "Kubernetes", "PostgreSQL", "MySQL", "MongoDB", "DynamoDB", "gRPC",
    "GraphQL", "REST", "AWS", "GCP", "Azure", "Docker", "Terraform", "React", "TypeScript",
    "Node.js", "Django", "FastAPI", "Spring", "Golang", "Rust", "CI/CD", "OAuth", "JWT",
    "SQL", "NoSQL", "S3", "Lambda", "Elasticsearch", "RabbitMQ", "Nginx", "p95", "SLA",
    "idempotent", "sharding", "LeetCode", "STAR",
)  # fmt: skip


def vocabulary_prompt(skills: list[str], extra_text: str = "") -> str:
    """'Software engineering interview. Terms: Kafka, Redis, …' from resume skills + job notes."""
    terms: dict[str, None] = {}
    for s in skills:
        if s.strip():
            terms.setdefault(s.strip(), None)
    # Capitalised or mixed-case tokens from job notes are likely product/tech names.
    for tok in _TERM.findall(extra_text):
        if tok.lower() in _COMMON:
            continue
        if any(c.isupper() for c in tok[1:]) or (tok[0].isupper() and len(tok) > 2):
            terms.setdefault(tok, None)
    for t in BASE_TERMS:
        if len(terms) >= MAX_TERMS:
            break
        terms.setdefault(t, None)
    prompt = "Software engineering interview. Terms: " + ", ".join(list(terms)[:MAX_TERMS])
    return prompt[:MAX_PROMPT_CHARS].rsplit(",", 1)[0] if len(prompt) > MAX_PROMPT_CHARS else prompt
