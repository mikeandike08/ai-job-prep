# Architecture Overview

Back to [[00 - Project Home]]

```
┌──────────────────────── User's machine (macOS / Windows) ───────────────┐
│                                                                          │
│  Frontend: TypeScript, React + Vite (browser now, Tauri later)           │
│   [[ADR-003 App Shell]]                                                  │
│   • Setup: resume upload, JD/company, type, length, difficulty           │
│   • Live interview: mic, audio playback, captions                        │
│   • Report + progress history, persona viewer/editor                     │
│            │  HTTP + WebSocket                                           │
│            ▼                                                             │
│  Backend: Python, FastAPI                                                │
│   • Interview orchestrator  — [[Interview Flow]]                         │
│   • Persona builder         — [[Interviewer Personas]]                   │
│   • LLM provider layer      — [[ADR-006 LLM Provider Layer]]             │
│       ├─ Anthropic provider — [[Claude Integration]] ───────────────────────► Anthropic API
│       └─ Ollama provider (later, "free mode")  ──► local Ollama           │   (user's key)
│   • Scoring / reports       — [[Scoring and Reports]]                    │
│   • Service manager: starts/stops Kokoro + Whisper                       │
│      │              │                  │                                 │
│      ▼              ▼                  ▼                                 │
│  SQLite file    Kokoro-FastAPI      Whisper STT                          │
│  [[ADR-005 SQLite]]  (TTS)          (speech→text)                        │
│                 [[ADR-001 TTS Engine]]   [[ADR-004 Speech to Text]]      │
│                                                                          │
│  OS keychain (via `keyring`): Anthropic API key — [[ADR-002 Claude Auth Model]]
└──────────────────────────────────────────────────────────────────────────┘
```

## Stack (decided 2026-11-17)
- **Frontend:** TypeScript, React, Vite. A charts library for progress. Talks to the backend over REST and a WebSocket for the live interview.
- **Backend:** Python 3.12+, FastAPI, SQLAlchemy 2 + Alembic, the `anthropic` SDK, `keyring`, `pypdf` / `python-docx` for resume text, managed with `uv`.
- **Services:** Kokoro-FastAPI and Whisper run as native processes managed by the backend (proposed). Docker compose is optional.
- **Repo layout (proposed):** `frontend/`, `backend/`, `personas/base_interviewer.md`, `ai-job-prep-info-vault/`.

## Data flow for one turn
1. User speaks → the browser captures audio → VAD detects end of turn → audio is sent to the backend.
2. Backend → Whisper → transcript text.
3. Backend adds the text to the conversation → LLM provider (streaming).
4. As sentences stream in, each one goes to Kokoro → audio chunks are streamed back to the browser and played.
5. The turn is saved to SQLite.

M1 is text-only, so steps 1–2 and 4 are replaced with typing and reading. Details: [[Voice Pipeline]].
