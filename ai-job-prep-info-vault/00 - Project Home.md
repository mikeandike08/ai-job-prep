# AI Job Prep — Project Home

> Up next: [[Next Round Plan]] (voice speed, question variety, a more human interviewer, call-style layout). Background: [[To Do Today]]

> Entry point for the vault. This vault is the **project memory**: plans, decisions, trade-offs, and how systems work. Claude reads from and writes to it as work progresses.

## What we're building
A mock-interview app for **software engineers**. The user uploads a resume, pastes a job description and/or company, picks **behavioral / technical / both**, and has a **spoken** interview with a Claude-powered interviewer. Afterwards the app writes a **report** (score + what to improve) and keeps a **score history** to track progress.

Full detail: [[Requirements]]

## Status
- **Phase:** v0.1 feature-complete (M0–M4): text + voice interviews, personas, free mode, reports, progress, costs, data controls, desktop app, Docker, release pipeline. Next: real-model + real-mic testing, barge-in, code editor (Later)
- **Last updated:** 2026-11-17
- Running log: [[Log]]
- Waiting on the owner: [[Open Questions]]

## Map of the vault
### Requirements & planning
- [[Requirements]] — what the owner asked for, verbatim-ish, plus derived requirements
- [[Open Questions]] — decisions that need the owner's call
- [[Roadmap]] — milestones M0–M4 + Later (tracked in GitHub)

### Architecture
- [[Architecture Overview]] — the whole system on one page

### Systems (how each piece works)
- [[Interview Flow]] — the lifecycle of one mock interview
- [[Interviewer Personas]] — `base_interviewer.md` + generated extensions
- [[Voice Pipeline]] — TTS (Kokoro) + STT (Whisper) + turn-taking
- [[Data Model]] — Postgres schema
- [[Scoring and Reports]] — rubric, report generation, progress tracking
- [[Claude Integration]] — how the app talks to Claude
- [[Code Editor]] — coding interviews: editor, sandboxed runs, problems, rubric v2 (built)
- [[System Design]] — system design interviews: whiteboard, prompt bank, rubric v3 (built)
- [[Free Mode]] — running interviews on a local model (Ollama): presets, hardware, caveats, as built

### Decisions (ADRs)
- [[ADR-001 TTS Engine]] — Kokoro-FastAPI chosen
- [[ADR-002 Claude Auth Model]] — bring-your-own API key, not subscription login
- [[ADR-003 App Shell]] — local web app first, desktop wrapper later
- [[ADR-004 Speech to Text]] — STT is required; local Whisper
- [[ADR-005 SQLite]] — SQLite now, Postgres-ready for accounts later
- [[ADR-006 LLM Provider Layer]] — provider interface; Claude now, local Ollama "free mode" later
- [[ADR-007 Local Voice Services]] — how Kokoro and Whisper are installed and run (native, pinned, localhost)
- [[ADR-009 Local Security]] — DNS-rebinding/cross-site protections, CSP
- [[ADR-010 Auto-updates]] — signed Tauri updates, ask-then-restart, parent watchdog
- [[ADR-011 Hosted Mode]] — accounts, per-user encrypted keys, tenant isolation, Fly deploy
- [[ADR-012 Postgres and Storage]] — Postgres, S3-compatible files, shared rate limits for multiple servers
- [[ADR-008 Desktop Packaging]] — Tauri launcher + bundled uv, Docker, release pipeline

### Research
- [[TTS Repo Evaluation]] — VoiceMode vs Kokoro-FastAPI vs AgentVibes
- [[Cost and Free Model Options]] — what API use costs per plan; free and local alternatives
- [[Accounts and Hosting]] — local sync vs hosted (BYOK) vs hosted with billing; recommendation and open questions

## Conventions for this vault
- One note per system / decision. Link liberally with `[[wikilinks]]`.
- Decisions go in `Decisions/` as ADRs with status: *Proposed → Accepted → Superseded*.
- Anything marked **(proposed)** has not been approved by the owner yet.
- Append to [[Log]] whenever something meaningful happens.
