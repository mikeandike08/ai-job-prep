# AI Job Prep

Mock software-engineering interviews with an AI interviewer tailored to the job you want: upload your resume, paste a job description or company, pick behavioral / technical / both, talk it through, and get a scored report with what to improve.

> Status: **v0.3**: text and voice interviews (behavioral, technical, coding with sandboxed Python/JS/TS, system design with a shared whiteboard), reports, progress, costs, free local mode, desktop app with signed auto-updates, Docker, and an optional hosted mode (accounts, bring-your-own-key, browser voice, Postgres/S3). Planning, decisions and system design live in the Obsidian vault at [`ai-job-prep-info-vault/`](ai-job-prep-info-vault/) (start at `00 - Project Home.md`). Roadmap: GitHub milestones.

## Layout

| Path | What |
|---|---|
| `backend/` | Python 3.12+, FastAPI, SQLAlchemy + Alembic (SQLite), Anthropic SDK behind a provider layer |
| `frontend/` | TypeScript, React, Vite |
| `ai-job-prep-info-vault/` | Project docs / decisions (Obsidian) |

## Install

### Desktop app (macOS, Windows)
Download the installer from [Releases](https://github.com/mikeandike08/ai-job-prep/releases):
- macOS: `*_aarch64.dmg` (Apple Silicon) or `*_x64.dmg` (Intel)
- Windows: `*_x64-setup.exe`

The builds are **unsigned**. On macOS, right-click the app and choose **Open** the first time. On Windows, click **More info → Run anyway**. The first launch downloads the app's engine (Python plus dependencies, ~300 MB) into your app-data folder. Voice is set up from **Settings → Voice**.

### Docker
```bash
docker compose up -d        # app on http://localhost:8000, plus the Kokoro voice service
docker compose --profile free up -d   # also run Ollama for free local models
```
The image is `ghcr.io/mikeandike08/ai-job-prep`. The app has **no login**, so the compose file publishes it on `127.0.0.1` only. In Docker, your API key is stored in the data volume (`/data/secrets.json`, owner-only) because there is no OS keychain.

## Develop

### Prerequisites (macOS and Windows)

- [uv](https://docs.astral.sh/uv/) (installs the right Python automatically)
- Node.js 22+ and npm
- A Claude API key from the [Claude Console](https://platform.claude.com) (pay-as-you-go). A Claude chat subscription such as Pro doesn't include API access.

## Run it

Two terminals:

```bash
cd backend
uv run jobprep            # http://127.0.0.1:8000  (API docs at /docs)
```

```bash
cd frontend
npm install
npm run dev               # http://localhost:5173  (proxies /api to the backend)
```

Open the app, go to **Settings**, and paste your API key. It's verified with Anthropic and stored in your OS keychain (macOS Keychain / Windows Credential Manager), never in the database.

### Try it without an API key (demo mode)

```bash
cd backend
JOBPREP_DEMO_LLM=1 uv run jobprep
```

Every AI step returns canned output, so you can click through the whole flow (resume, interviewer prep, live interview) without a key. A banner on the home page shows when demo mode is on. On Windows PowerShell: `$env:JOBPREP_DEMO_LLM=1; uv run jobprep`.

### Where data lives

The SQLite database, generated personas, resumes and recordings go in:

- macOS: `~/Library/Application Support/AIJobPrep/`
- Windows: `%APPDATA%\AIJobPrep\`

Set `JOBPREP_DATA_DIR` to use another folder (handy for development).

### Checks

```bash
cd backend
uv run pytest             # no API key or network needed: providers are faked/mocked
uv run ruff check . && uv run ruff format .
uv run alembic revision --autogenerate -m "describe change"   # after changing models
```

```bash
cd frontend
npm test
npm run lint
npm run typecheck
```

CI runs both on macOS and Windows for every PR.

### LLM provider layer

All model calls go through `backend/src/jobprep/llm/`. App code never imports the `anthropic` SDK directly; it asks `ProviderFactory.for_task(...)` for the provider and model configured for that task (resume parsing, persona building, interview planning, live interviewer, grading). See vault: `Decisions/ADR-006 LLM Provider Layer.md`. A free local provider (Ollama) is planned for M1.

### Desktop app (Tauri)
The desktop app is a thin launcher (`desktop/`). It bundles the backend source, the built frontend and a `uv` binary. On launch it runs `uv sync` into the app-data folder, starts `jobprep-serve` on a free local port, and opens a window on it. See vault: `Decisions/ADR-008 Desktop Packaging.md`.

```bash
cd frontend && npm run build
cd ../desktop && npm install && npm run fetch-uv
npm run build -- --bundles app      # needs the Rust toolchain
```

### Releases
Push a tag like `v0.1.0`. `.github/workflows/release.yml` builds the macOS (arm64 and x64) and Windows installers into a **draft** GitHub Release, and `docker.yml` publishes the image to GHCR.
