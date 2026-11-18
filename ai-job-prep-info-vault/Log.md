# Log

Back to [[00 - Project Home]]

Newest first. One entry per meaningful event.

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
