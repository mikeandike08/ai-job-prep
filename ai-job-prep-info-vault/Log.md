# Log

Back to [[00 - Project Home]]

Newest first. One entry per meaningful event.

## 2026-11-21
- Owner: transcription still slow, and on their PC "Transcribing…" hung for over 2 minutes. Fixes are in [[Voice Pipeline]] § Speed and hang fixes: piece timeouts, shorter pieces, WAV speech (about 2× faster), Whisper and Kokoro warmed at launch, and timings in backend.log.
- Found on the Mac: its database lacked `llm_usage.user_id` (the Costs page failed). My dev server had run an early draft of migration 0009 on the real data folder. Migration 0011 repairs it where it's missing.

## 2026-11-20 (v0.4.0)
- Release v0.4.0: the call-style room, transcription while speaking, the more natural interviewer, and varied repeat questions.

## 2026-11-20 (call layout)
- The interview room looks like a video call:
  - an interviewer tile with initials and a speaking ring;
  - your tile with an optional webcam;
  - live captions;
  - a meeting-chat side panel (also the text-mode layout);
  - a control bar.
- Coding and design keep the work as the stage. See [[Next Round Plan]] § As built.

## 2026-11-20 (transcribe while speaking)
- Answers are cut at pauses and transcribed piece by piece while the candidate talks, so only the last few seconds remain when they stop. Live captions of your own words.
- The voice is warmed up when the room opens, and a long first sentence is split at its first comma. See [[Voice Pipeline]].

## 2026-11-20 (interviewer realism and variety)
- The base interviewer (v3) reacts to specifics before asking, and pushes back at least once per main question (gentle, firm, sceptical by difficulty). "Great answer" is allowed but not the default.
- Plans list probe points.
- Repeat practice for the same job/company sends the planner earlier questions, focus areas and weak areas: at most about 1 in 4 revisited, weakest first. See [[Next Round Plan]].

## 2026-11-20 (v0.3.1)
- Release v0.3.1: cheaper company research (2 searches, medium effort, 450-word notes, per-company reuse) and a clear message when the database is newer than the app. The dev server now has its own data folder.

## 2026-11-19 (v0.3.0)
- Release v0.3.0: system design, the new home page, review before sending, signed auto-updates, hosted mode (accounts, browser voice, Postgres/S3), security hardening, and the coding-score fix.

## 2026-11-19 (API key help)
- Step 1 on the landing page and the API key box in Settings now have a "Get a Claude API key ↗" button (Console API keys page) and an expandable 4-step guide:
  - create a Console account (separate from a chat subscription);
  - buy pay-as-you-go credits on Billing;
  - create a key (shown once);
  - paste it here and set a budget.

## 2026-11-19 (Postgres and storage)
- The hosted app can run on several servers:
  - Postgres via `JOBPREP_DATABASE_URL` (the whole suite passes on Postgres 16, plus a new CI job);
  - resumes in any S3-compatible bucket;
  - sign-in rate limits in the database.
- SQLite and the local folder remain the default. See [[ADR-012 Postgres and Storage]].

## 2026-11-18 (browser voice)
- Hosted users can talk again: Kokoro and Whisper run in the browser (one ~190 MB download per browser, proxied and cached by our server, strict CSP kept).
- Added COEP for threads, which almost doubled speech speed.
- Fixed a gzip Content-Length bug in the runtime proxy.
- See [[Voice Pipeline]] § Browser engine.

## 2026-11-18 (hosted mode)
- The owner chose hosted with users bringing their own key. Built `JOBPREP_MODE=hosted`:
  - email and password accounts;
  - per-user encrypted API keys;
  - a sign-in screen and account menu;
  - server voice and local models off;
  - `fly.toml`.
- Fixed cross-user leaks in usage, export, delete-all and the interview WebSocket. Not deployed yet. See [[ADR-011 Hosted Mode]].

## 2026-11-18 (landing page)
- Home is now a landing page ordered by what you do next:
  - a hero with one primary action that adapts (get set up / start / resume an in-progress interview);
  - three numbered steps with done/to-do states (connect AI → resume → start);
  - tabs for the less essential parts (your interviews, what you can practice, how it works).
- The top bar gains a "Start interview" button. The practice cards deep-link to New interview with the type preselected.

## 2026-11-18 (accounts and hosting research)
- Compared three shapes: local plus sync, hosted BYOK, and hosted with billing. Recommended hosted BYOK first, with voice moved into the browser (kokoro-js, browser Whisper) so the server stays cheap. Six questions sent to the owner. See [[Accounts and Hosting]].

## 2026-11-18 (system design)
- New interview type: System design with an Excalidraw whiteboard (fonts self-hosted under the CSP), a 15-prompt classic bank plus tailored prompts, the board described to the model as boxes and connections, and rubric v3 (design group). Also fixed: reports never showed the coding score group. See [[System Design]].

## 2026-11-18 (review transcript)
- New voice setting "Let me review and edit each spoken answer before it's sent" (migration 0007). The transcript waits in the composer; Send keeps the recording, Record again discards it. See [[Voice Pipeline]].

## 2026-11-18 (auto-updates)
- Desktop app checks a signed `latest.json` feed on launch and offers "Update and restart". Tested locally: 0.2.0 updated itself to 0.2.1. Also fixed backends left running when the app is force-killed (parent-PID watchdog). **Blocker:** the repo is private, so the GitHub feed isn't reachable yet. See [[ADR-010 Auto-updates]].

## 2026-11-18 (security hardening)
- Host allow-list, Origin checks for WebSockets and writes, security headers, CSP. Verified against the production build in the browser. See [[ADR-009 Local Security]].

## 2026-11-18 (v0.2.0 release race)
- The v0.2.0 build succeeded, but the parallel jobs **created two draft releases for the same tag** (the Intel Mac files landed in a second draft). Fixed by hand: moved the 2 Intel files into the main draft (sizes verified), deleted the duplicate draft, and published v0.2.0 with all 6 files. Fixed for good in the workflow: a `create-release` job makes the draft once, and the build jobs upload to it by `releaseId`. Release notes now live in `.github/release-notes.md`.

## 2026-11-18 (v0.2.0)
- Released v0.2.0: coding interviews (CodeMirror editor, sandboxed Python/JS/TS runs, tailored problems validated in the sandbox, 36-problem LeetCode-mapped bank, mix/classic/tailored styles) and rubric v2. v0.1.0 already had data export/delete, costs, desktop and Docker.

## 2026-11-18 (LeetCode mix)
- Owner asked for a mix of real LeetCode problems and company-tailored ones. Not copying or scraping LeetCode (copyright, Premium data). Instead: 34 classic bank problems mapped and linked to their LeetCode numbers (12 new), plus a per-interview Problem style (Mix / Classic / Tailored), with the planner choosing the classic that fits the company. See [[Code Editor]] § LeetCode mix.

## 2026-11-18 (code editor PR 3: done)
- Sandboxed runs for Python (Pyodide 314.0.7, served and cached by the backend) and JS/TS (worker + sucrase), Run tests UI, run results to the interviewer and grader, and in-browser verification of generated problems with bank fallback. Browser-verified: wrong solution 3/6 with real errors and stdout; correct Python/JS/TS 6/6; infinite loop timed out; five sandbox-escape attempts all failed with zero requests reaching the backend. See [[Code Editor]] § PR 3.

## 2026-11-18 (code editor PR 2)
- Problems: language-neutral spec, starters for 6 languages generated from it, validated generated problems with bank fallback, and a 24-problem curated bank with every reference verified in CI. See [[Code Editor]] § PR 2. Browser check: a hard bank problem (edit distance) loaded with a Python stub; switching to Java swapped in the correct `editDistance(String a, String b)` stub.

## 2026-11-18 (code editor PR 1)
- Built the editor and interviewer integration: coding type and option, problem in the plan, CodeMirror split room, change-only code snapshots, base persona v2, rubric v2, final code on the report. See [[Code Editor]] § As built. Verified in the browser: real CodeMirror (highlighting, indent), the code snapshot reached the interviewer, and the layout holds at 508 px.

## 2026-11-18 (code editor researched)
- Researched the in-app editor. **CodeMirror 6 over Monaco** (~1 MB vs ~100 MB; no worker/CSP friction in the desktop app). Owner chose: Python + JS/TS run sandboxed in the browser (Pyodide / Web Worker); problems tailored by Claude, validated against a reference solution, with a bank as fallback; a coding option on technical interviews plus a "Coding" type; languages Python, JS/TS, Java, C++, Go. Plan: [[Code Editor]], three PRs.

## 2026-11-18 (release fix)
- The first `v0.1.0` release run built all installers but failed to upload them (`GITHUB_TOKEN is required`): `tauri-action` needs the token as an env var. Fixed in #43, and the `v0.1.0` tag was moved to the fixed commit. No release had been created, so nothing was half-published.

## 2026-11-18 (M4 built)
- #41 merged: data export/delete (#31) and cost dashboard with monthly budget (#29).
- Desktop app (#28), Docker and the release pipeline: see [[ADR-008 Desktop Packaging]]. Rust 1.100 installed via rustup (owner approved; `--no-modify-path`, so cargo lives at `~/.cargo/bin`).
- Barge-in (#30) is parked until a microphone is available for testing.

## 2026-11-18 (M3 built)
- Voice end to end: Kokoro service manager, sentence-by-sentence speech with prefetching, Whisper transcription with a vocabulary hint, hands-free and click-to-answer modes, captions toggle, opt-in recordings, Settings → Voice (setup, voice picker with quality grades, speed, preview). See [[Voice Pipeline]] § As built.
- In the browser: the interviewer's sentences were spoken via Kokoro. The owner typed an answer through "Type instead", and the reply was spoken. The browser pane blocks the microphone, which exposed a silent wait; fixed with a "waiting for microphone permission" state.

## 2026-11-18 (voice services installed)
- Owner approved installing Kokoro and Whisper and **deferred Ollama** (disk). Installed natively into the app-data folder. See [[ADR-007 Local Voice Services]] for gotchas and measurements.
- Whisper now runs in-process via faster-whisper (ADR-004 amended).

## 2026-11-18 (M2 built)
- PR #38 (free mode) merged. M2 covers the rubric v1 grader, reports, and the progress page. See [[Scoring and Reports]] § As built.
- The chart follows the dataviz spec: one series, 2px line, ringed 8px dots, hairline grid, hover tooltip, table fallback. The series color is validated against both themes.

## 2026-11-18 (M1 built)
- Owner allowed merging without review. The owner had already merged #34 and #35 themselves, but #35 landed on the stacked base branch, so I re-landed it via #36. Lesson: **don't stack PRs**; base every PR on `main`.
- PR #37 (merged): `base_interviewer.md` v1, resume parsing, jobs, persona builder (web research, cached, editable), interview plan, live text interview over WebSocket, usage logging, and **demo mode** (`JOBPREP_DEMO_LLM=1`) for using the UI without a key.
- Free-mode PR: `OllamaProvider`, Best / Hybrid / Free presets, Settings → AI mode (Ollama status, model downloads). See [[Free Mode]].
- The audio-recording toggle (#12) is deferred to M3, since nothing records yet.
- **Not yet tested with a real model.** The owner has no API key yet, and Ollama isn't installed on the dev machine. Everything was verified with fake/demo providers and a mocked Ollama.

## 2026-11-18 (M0 built)
- Owner said: build as needed, commit/push/PR freely, ask for review before merging.
- PR #34: vault docs. M0 PR (stacked on #34): FastAPI backend (config + per-OS data dir, SQLite + Alembic initial schema, LLM provider layer with `AnthropicProvider` + `FakeProvider` + per-task routing, keychain API-key settings), React/Vite frontend (Home + Settings), CI on macOS + Windows.
- Choices made while building:
  - Every Claude call opts into **server-side refusal fallbacks** (`fallbacks: "default"`).
  - Default model is `claude-opus-5-5` for all tasks. Effort: interviewer `low`, plan/resume `medium`, persona/grading `high`. All of these can be changed in Settings.
  - Prompt caching: a breakpoint on the last stable system part, plus automatic caching for the conversation.
  - Web search cost per search in `pricing.py` is a placeholder and still needs checking.
- Verified: 24 backend tests and 3 frontend tests pass. A manual run showed a fake key being rejected by the real Anthropic API, and a model change being saved.

## 2026-11-17 (free mode moved up)
- Owner decided: move free mode into M1, keep M0 on Claude, and get their own Claude access. On GitHub, #26 and #27 moved to M1, the old M4 milestone was removed, and M5 was renamed **M4: Polish & desktop**.

## 2026-11-17 (no Team key)
- Owner clarified that the Team plan is provided to them and isn't theirs, so they have no API key or credits. Options are recorded in [[Cost and Free Model Options]]. Proposed moving free mode earlier; this is pending owner approval in [[Open Questions]].

## 2026-11-17 (free mode)
- Owner asked how a free model would work. Wrote [[Free Mode]]: Ollama setup flow, Best / Hybrid / Free presets, per-task differences, hardware guide, caveats.

## 2026-11-17 (planning complete)
- Owner answered questions 5–16. Changes: **SQLite** instead of Postgres ([[ADR-005 SQLite]]); **TypeScript frontend + Python/FastAPI backend**; single user for now; v1 "technical" means spoken questions about the user's own work, with the code editor deferred; web company research on; personas editable but not prompted; audio recording opt-in; user picks length and difficulty; macOS + Windows.
- Owner is on a **Team** plan. Linking a Console org is explained in [[Cost and Free Model Options]].
- Provider layer accepted and expanded: [[ADR-006 LLM Provider Layer]].
- [[Roadmap]] revised. GitHub: 7 milestones (M0–M5 + Later), 6 `area:*` labels, **33 issues (#1–#33)** on mikeandike08/ai-job-prep.
- New open questions: Team-credit ownership/permission, and native vs Docker services.

## 2026-11-17 (later)
- Owner accepted push-backs 1–5. ADR-001 through ADR-004 are now **Accepted**.
- Owner asked whether the API costs more than the subscription. Research: Max/Ultra/Team include monthly API credits; Pro does not. Estimate: about $0.02–$0.50 per interview. Free and local options are compared in [[Cost and Free Model Options]].
- New questions 15–16 (which plan; provider interface for a future free mode) are in [[Open Questions]].

## 2026-11-17
- Project kicked off. Owner described the app: [[Requirements]].
- Evaluated the 3 TTS repos → Kokoro-FastAPI proposed: [[TTS Repo Evaluation]], [[ADR-001 TTS Engine]].
- Flagged: API key ≠ subscription; MCP not needed to call Claude ([[ADR-002 Claude Auth Model]]); STT is a missing requirement ([[ADR-004 Speech to Text]]).
- Drafted architecture, systems notes, roadmap. Questions sent to owner: [[Open Questions]].
