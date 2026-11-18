# ADR-001: TTS Engine — Kokoro-FastAPI

Back to [[00 - Project Home]] · Status: **Accepted** (2026-11-17)

## Context
We need natural-sounding speech for the interviewer with low delay. The owner suggested three repos. Full comparison: [[TTS Repo Evaluation]].

## Decision
Run **Kokoro-FastAPI** as a local sidecar service (Docker, or `uv` on Apple Silicon for GPU speed). The app calls its OpenAI-compatible `/v1/audio/speech` endpoint with `stream: true`.

## Why
- Clean HTTP API; any app stack can call it.
- Free, local, private (resume/interview audio never leaves the machine for TTS).
- Streaming + sentence chunking → interviewer starts speaking before Claude's whole reply is synthesized.
- OpenAI-compatible → easy to add a cloud TTS fallback later.

## Trade-offs
- Adds a service to install. Docker is the easiest path but is a heavy prerequisite for non-developers. Fine for our audience (SWEs).
- Kokoro voices are good but not as expressive as top cloud TTS.
- On Apple Silicon the Docker image is CPU only; native `uv` run gets GPU (MPS).

## Rejected
- **VoiceMode** as a dependency — host is Claude Code, not our app. We borrow its STT/VAD ideas instead ([[ADR-004 Speech to Text]]).
- **AgentVibes** — hook-based narration, no app API.

See [[Voice Pipeline]].
