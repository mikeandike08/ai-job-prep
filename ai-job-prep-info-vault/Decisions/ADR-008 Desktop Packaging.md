# ADR-008: Desktop Packaging (Tauri launcher + bundled uv) and Docker

Back to [[00 - Project Home]] · Status: **Accepted** (2026-11-18). The owner asked for a desktop app, Docker, and installers on GitHub, with unsigned builds acceptable.

## Desktop
- **Tauri 2** (stable; 3.0 is still alpha) as a **thin launcher**, not a rewrite. See [[ADR-003 App Shell]].
- The bundle contains the backend source (`pyproject.toml`, `uv.lock`, `src/`), the built frontend, and a pinned **`uv` binary as a sidecar** (`desktop/scripts/fetch-uv.mjs`, uv 0.12.23).
- Launch sequence (`desktop/src-tauri/src/main.rs`):
  1. Show a splash screen.
  2. Run `uv sync --frozen --no-dev --no-editable --python 3.12` into `<data>/AIJobPrep/runtime/venv`. The first launch downloads Python and dependencies (~264 MB venv); later launches are a quick no-op check. uv's output is shown on the splash.
  3. Start `jobprep-serve` on a free `127.0.0.1` port with `JOBPREP_STATIC_DIR` (the bundled frontend), `JOBPREP_UV_PATH` (the bundled uv, used for the Kokoro install) and a random `JOBPREP_SHUTDOWN_TOKEN`.
  4. Navigate the window to the backend URL once `/api/health` answers. Same origin means the API, WebSocket and microphone (localhost counts as a secure context) all behave as they do in the browser.
  5. On quit: `POST /api/system/shutdown` with the token, so uvicorn exits gracefully and its lifespan stops Kokoro. Wait up to 10 s, then kill.
- **Why not PyInstaller?** faster-whisper, CTranslate2 and PyAV make frozen builds fragile and huge, and each OS needs its own spec. uv gives one code path, real wheels, and updates by simply shipping a new lockfile.
- **Why not git for Kokoro?** Windows machines often lack git, so the Kokoro install now downloads the release zip from codeload.github.com.
- Data lives in the same folder as dev/browser use (`~/Library/Application Support/AIJobPrep`, `%APPDATA%\AIJobPrep`), so the desktop app and `uv run jobprep` share data.
- **Unsigned** (owner OK'd). macOS needs a right-click → Open the first time; Windows needs SmartScreen → Run anyway.
- `Info.plist` has `NSMicrophoneUsageDescription`.

### Verified on the dev Mac (Apple M5, macOS 26.6)
- `.app` is 42 MB. First launch to a working UI took **8 s** because uv's cache was warm; expect minutes on a fresh machine. The backend log shows the UI's API calls. Quitting shut down cleanly with no leftover processes.
- **Local build gotcha:** this Mac's default SDK (`MacOSX27.0.sdk`, newer than the installed Command Line Tools linker) fails to link (`unknown architecture` in `libSystem.tbd`). Build with `SDKROOT=/Library/Developer/CommandLineTools/SDKs/MacOSX26.5.sdk`. CI runners aren't affected.
- **Not verified:** the Windows build (CI builds it), and microphone access inside the WKWebView (needs a real mic).

## Docker
- A multi-stage `Dockerfile`: Node builds the frontend; `python:3.12-slim` + uv installs the backend into `/opt/venv`; it runs as a non-root user with data on the `/data` volume.
- **Secrets:** containers have no keychain, so `JOBPREP_SECRETS_BACKEND=file` keeps the key at `/data/secrets.json` (mode 600).
- `docker-compose.yml`: `app` (published on **127.0.0.1 only**, since there's no auth), `kokoro` (official `kokoro-fastapi-cpu:v0.10.0` image, reached via `JOBPREP_KOKORO_URL`), and an optional `ollama` behind the `free` profile. Whisper models download into the data volume from Settings → Voice.
- **Not verified locally** (the Docker daemon isn't running here). The `docker.yml` workflow builds the image on PRs and smoke-tests `/api/health` and the served UI.

## Release pipeline
- `.github/workflows/release.yml`: when a `v*` tag is pushed, a `create-release` job makes **one** draft release (notes from `.github/release-notes.md`). Then macOS arm64 + x64 and Windows x64 build with `tauri-action` and upload to it by `releaseId`. Without this, the parallel jobs raced and created duplicate drafts (seen on v0.2.0). After the build, check that the draft has 6 files and publish it.
- `.github/workflows/docker.yml`: on `main` it pushes `ghcr.io/<repo>:latest`; on tags it pushes semver tags as well (amd64 + arm64).
