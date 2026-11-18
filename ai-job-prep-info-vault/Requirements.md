# Requirements

Back to [[00 - Project Home]]

## Stated by the owner (2026-11-17)
1. User opens the app and can **start a mock interview**.
2. User pastes a **job description and/or company name**; the interviewer is tailored toward what that company likely wants.
3. User chooses **behavioral**, **technical**, or **both**.
4. **TTS** so the interview feels like a real one.
5. At the end, the app writes a **report**: how the user did and what to improve; shown in the app.
6. Keep a **history of scores** to track progress.
7. User **uploads a resume**; the AI asks questions based on it.

### Technical constraints stated
- Desktop app preferred; a web app is acceptable if easier. → [[ADR-003 App Shell]]
- Pick the best of three TTS repos (VoiceMode, Kokoro-FastAPI, AgentVibes). → [[ADR-001 TTS Engine]]
- User connects their own Claude access; **Claude only** for now. → [[ADR-002 Claude Auth Model]]
- **Postgres** for user data. → [[Data Model]]
- Claude generates interviewer `.md` files: a `base_interviewer.md` with default behavior, plus extensions tailored to a job description. → [[Interviewer Personas]]

## Derived requirements (Claude's reading — need confirmation)
These fall out of the above but weren't said explicitly. See [[Open Questions]].
- **Speech-to-text** is required: a spoken interview needs the user to *answer* by voice too. → [[ADR-004 Speech to Text]]
- **Technical interviews need a code surface.** Voice alone doesn't work for coding questions; we need an in-app editor the interviewer can read. → [[Interview Flow]]
- **A stable scoring rubric** so scores are comparable over time. → [[Scoring and Reports]]
- **A transcript** of every interview, stored, so reports can be regenerated and the user can review.
- **Resume parsing** (PDF/DOCX → structured profile) done once and reused.
- **Secure local storage of the API key.**

## Confirmed by the owner (2026-11-17)
- **Platforms:** macOS and Windows.
- **Stack:** TypeScript frontend, Python backend. → [[Architecture Overview]]
- **Database:** SQLite (changed from Postgres). → [[ADR-005 SQLite]]
- **Users:** a single local user for now; accounts may come later.
- **Technical interviews (v1):** spoken technical questions about the user's own work and the role's stack, with **no code editor**. An in-app editor is planned for later. → [[Interview Flow]]
- **Company research:** Claude may search the web. → [[Interviewer Personas]]
- **Persona editing:** allowed, but the user is not prompted to do it.
- **Audio recording:** an opt-in option.
- **Length and difficulty:** the user chooses both.
- **Free/local model option:** build a provider layer now. → [[ADR-006 LLM Provider Layer]]

## Out of scope (for now)
- Non-Claude cloud models. A local Ollama "free mode" is planned for a later milestone.
- Non-SWE roles.
- Multi-user hosting / accounts.
- In-app code editor and running code.
