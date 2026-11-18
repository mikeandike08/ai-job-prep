# Roadmap

Back to [[00 - Project Home]] · Tracked as GitHub milestones and issues on `mikeandike08/ai-job-prep`

Updated 2026-11-17 after the owner answered [[Open Questions]]. Free mode was moved into M1. M0 still builds the Claude provider, and the owner is getting their own Claude API access.

## M0: Foundation
Monorepo layout (`frontend/` React+Vite+TS, `backend/` FastAPI+uv), SQLite + SQLAlchemy + Alembic with the initial schema ([[Data Model]]), app-data folder per OS, the LLM provider interface with `AnthropicProvider` and `FakeProvider` ([[ADR-006 LLM Provider Layer]]), Settings with the API key stored in the keychain and validated, and CI (lint + tests on macOS and Windows).

## M1: Text interview (core loop)
Resume upload and parse, JD/company input, `base_interviewer.md`, persona build with web search and a quiet view/edit link, interview setup (type / length / difficulty), interview plan, chat-style interview over WebSocket with streaming, timekeeping and wrap-up, transcript saved, usage/cost logging, plus **free local mode**: `OllamaProvider` and per-task model routing with Best / Hybrid / Free presets ([[Free Mode]]). Moved up from the old M4 on 2026-11-17.

## M2: Reports & progress
Rubric v1 (behavioral + spoken technical + resume), grading call with structured output, report page, history list, progress chart (grouped by grader model and rubric version), partial reports.

## M3: Voice
Kokoro and Whisper service manager (native, with Docker optional), sentence-streamed TTS, STT with VAD end-of-turn plus push-to-talk, captions, type-instead fallback, voice settings, opt-in audio recording.

## M4: Polish & desktop
Tauri wrapper for macOS and Windows, installers, cost dashboard, barge-in, data export/delete.

## Later
In-app code editor for coding interviews (rubric v2), code execution, accounts and hosting (Postgres), more providers.

Text comes before voice because the interviewer, personas and scoring are the core value. They are easier to tune without the audio loop, and voice is then layered on top.
