# ADR-003: App Shell — Local Web App First, Desktop Wrapper Later

Back to [[00 - Project Home]] · Status: **Accepted** (2026-11-17)

## Context
Owner prefers desktop, will accept web if easier. We already need two local services (Kokoro TTS, Postgres) and probably a third (Whisper STT).

## Options
| Option | Pros | Cons |
|---|---|---|
| **A. Local web app** (frontend + backend, `docker compose up`, open `localhost`) | Fastest to build; browser gives us mic access, audio playback, a code editor (Monaco) for free; one compose file starts everything | Feels less "app-like"; user opens a browser tab |
| **B. Tauri** desktop wrapping the same web UI | Small native app, real window, OS keychain access | Rust toolchain; still needs the sidecar services |
| **C. Electron** | Mature, everything in JS | Large bundle; still needs the sidecar services |

## Decision
Build **A** first, structured so the UI can be dropped into **Tauri (B)** later without a rewrite. The hard parts (voice loop, Claude integration, scoring) are the same either way.

## Platforms (owner, 2026-11-17): macOS and Windows
- **Stack:** TypeScript frontend (React + Vite) and a Python backend (FastAPI). → [[Architecture Overview]]
- With SQLite ([[ADR-005 SQLite]]) we no longer need a database server. That leaves Kokoro and Whisper as the only extra services.
- **Proposed:** Docker becomes *optional*. Because the backend is Python, it can install and start Kokoro and Whisper as native processes with `uv`. This gives GPU speed on Apple Silicon, where the Docker image is CPU-only, and avoids requiring Docker Desktop on Windows. A `docker compose` path stays available for anyone who prefers it.
- Windows specifics: Kokoro ships `start-cpu.ps1` / `start-gpu.ps1`. The API key goes in Windows Credential Manager through Python `keyring`. Install and audio need testing on Windows from M0 onward, not saved for the end.

## ~~Note on Postgres~~
Superseded by [[ADR-005 SQLite]]. The owner chose SQLite on 2026-11-17.

Related: [[Architecture Overview]], [[Open Questions]]
