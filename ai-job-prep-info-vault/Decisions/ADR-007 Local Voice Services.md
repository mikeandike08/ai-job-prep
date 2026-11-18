# ADR-007: Installing and Running the Local Voice Services

Back to [[00 - Project Home]] · Status: **Accepted** (2026-11-18, owner approved installing Kokoro and Whisper; Ollama deferred because of disk size)

## Decision
- **Kokoro-FastAPI** ([[ADR-001 TTS Engine]]) is cloned at a **pinned release tag** (currently `v0.10.0`) into `<app data>/services/kokoro-fastapi/` and installed with `uv sync --extra cpu`. On macOS this torch build includes Apple GPU (MPS) support, and the service is started with `DEVICE_TYPE=mps`. Model weights are downloaded with the repo's own `download_model.py`. It runs as a child process of our backend on `127.0.0.1:8880`. It's never exposed beyond localhost.
- **Whisper** runs in-process through faster-whisper ([[ADR-004 Speech to Text]], amended).
- **Docker is optional**, not required. This confirms the open question about running the services natively.
- The backend's **service manager** (issue #21) automates this: install, start on demand, health-check, stop on exit. On Windows it uses the same steps, with Kokoro on CPU or with CUDA when an NVIDIA GPU is present.

## Why native over Docker
Native gives the Apple GPU (the Docker image is CPU-only on Mac), avoids requiring Docker Desktop on Windows, and keeps the install to "the app does it for you".

## Install gotchas found on the dev Mac (2026-11-18)
- Kokoro's `misaki[ja]` pulls in **`pyopenjtalk`**, which must be compiled with `cmake`, and that isn't on a stock Mac. We only need English, so we install with `uv sync --extra cpu --no-install-package pyopenjtalk`. Kokoro starts and speaks English fine without it.
- **faster-whisper 1.2.1 breaks with PyAV ≥ 16** (`metadata_errors` argument removed). The backend pins `av<16`.
- Kokoro logs "Initializing Kokoro V1 on cuda", but then moves the model to MPS. That's cosmetic.

## Measured (dev Mac: Apple M5, 16 GB)
| Thing | Size | Speed |
|---|---|---|
| Kokoro (repo + venv + model) | 1.3 GB | ~10 s warm-up at start; **~0.2 s to first byte**, 1–2 s for a full sentence (mp3) |
| Whisper `small.en` (int8, CPU) | 464 MB | ~0.9 s load; **~0.9 s for a 5 s answer** once warm |
| Whisper accuracy | | Heard "Redis" as "Riddies" until given a vocabulary hint (`initial_prompt`) with the job's tech terms, then perfect. **We build that hint from the resume skills + job notes.** |
| Kokoro voices | 72 | Some carry a quality grade (`af_heart` A, `af_bella` A-). Filter to English (`a*`/`b*`) and show the graded ones first |
