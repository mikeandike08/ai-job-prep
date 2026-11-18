# Interview Flow

Back to [[00 - Project Home]] · Part of [[Architecture Overview]]

## Lifecycle of one mock interview
1. **Setup**
   - Resume: uploaded once, parsed into a profile, and reused. The user can replace it. → [[Data Model]]
   - Job description and/or company name pasted.
   - **Type:** behavioral / technical / both.
   - **Length:** 15 / 30 / 45 / 60 min. **Difficulty:** easy / medium / hard. Both are chosen by the user.
   - **Record audio?** A per-interview toggle, with the default taken from settings.
2. **Persona build.** The LLM researches the company on the web and writes a job-specific extension of `base_interviewer.md`. It is cached per JD, so running the same job again is instant and free. A quiet "View / edit interviewer" link is shown, but the user is **not prompted** to review it. → [[Interviewer Personas]]
3. **Interview plan.** A short hidden plan: which competencies to probe, a rough list of questions, and a time budget per section, scaled to the chosen length and difficulty.
4. **Live interview** (text in M1, voice from M3 — [[Voice Pipeline]]). The interviewer:
   - opens with a greeting and an intro,
   - asks resume-based questions ("Tell me about the X project…"),
   - asks behavioral questions with STAR-style follow-ups,
   - asks technical questions (see below),
   - watches the clock and wraps up, leaving time for "Do you have any questions for me?".
5. **End.** The user or the interviewer ends it, and the full transcript is saved.
6. **Report.** A separate LLM call grades the transcript against a fixed rubric. → [[Scoring and Reports]]
7. **History.** The report is shown and its score is added to the progress chart.

## What "technical" means in v1 (owner, 2026-11-17)
**Spoken technical questions about the candidate's own work and the role's stack, with no coding.** Examples:
- "You used Redis in project X. Why Redis, and what would you change at 10× the load?"
- "Walk me through how you'd design the notification system from your internship."
- Concept questions tied to the JD's stack, such as REST vs gRPC, indexes, React rendering, or concurrency.
- Light system design, scaled to seniority and difficulty.

Depth comes from follow-ups: probe "why", trade-offs, failure modes, and what they would do differently.

**Later (post-v1): in-app code editor.** Voice is for discussion and the editor is for code. Each turn sends the editor contents, and code may be executed. Tracked as a future milestone in [[Roadmap]].

## Edge cases to handle
- The user goes silent or says "can you repeat that?" → the interviewer repeats or rephrases.
- The user interrupts while the interviewer is speaking (barge-in) → stop the audio and listen (later).
- Network or API failure mid-interview → keep the transcript and allow resuming.
- Ending early → still generate a report, marked as partial.
