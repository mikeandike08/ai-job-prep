# To do today (2026-11-19)

Back to [[00 - Project Home]] · Reported by the owner after installing **v0.3.0**. Items 1–3 shipped in v0.3.1; items 4–7 are planned in [[Next Round Plan]].

## 1. Cut AI cost per interview (high priority)
**Problem:** pressing *Start interview* cost **about $0.20 just for the company research**.
**Owner's measurements (2026-11-20):**
- The first company research costs $0.20–0.30 (**about 55k tokens**).
- After that, each interview costs about $0.20.
- So the research step is the main target. Planning, every interviewer turn and grading come on top, so a full interview could reach **about $1**. That's far too expensive; [[Cost and Free Model Options]] estimated $0.02–$0.50.

**Done (2026-11-20), PR "Cut company research cost"; estimates still to be measured on a real run:**
- **Searches:** at most 2 (they were up to 5; search results are most of the input tokens).
- **Effort:** research runs at medium (was high; thinking is billed as Opus output, $20/M).
- **Prompt:** a short interviewer brief instead of the whole `base_interviewer.md` (research prompt ~480 tokens, was ~2.3k).
- **Notes:** capped at 450 words. They're also sent with every interview turn, the plan and grading, so this trims every interview too.
- **Reuse:** another job at a company researched in the last 30 days reuses those notes with **no web search**.
- **Caching:** already on for every streamed call, including research. Web search adds its own cache points after results.
- **Not changed (owner's call):** the research model. Sonnet 5.5 is half Opus's price per token; switch it in Settings → Models (advanced).

**First, measure** where the money goes before changing anything. The `llm_usage` table has tokens, cache reads/writes, web searches and cost per task (`persona_build`, `interview_plan`, `interviewer_turn`, `grade_report`, `resume_parse`). Break down one real interview by task.

**Likely culprits and ideas (to confirm with the numbers):**
- **Research (`persona_build`)** runs on the best model (Opus) with web search:
  - search results add lots of input tokens, plus a per-search fee;
  - cap the number of searches (`max_uses`);
  - use a cheaper model (Sonnet/Haiku) for research;
  - lower `max_tokens`;
  - skip or shorten research when the job description is already detailed.
- **Reuse research per company:** the same company (even across different jobs) shouldn't be researched again each time. Cache personas by company, with an expiry.
- **Planning (`interview_plan`, `max_tokens=8000`):** a cheaper model, shorter output.
- **Live turns:** check that prompt caching actually hits (cache-read tokens > 0 from turn 2), and consider Sonnet/Haiku as the default interviewer.
- **Grading:** probably fine on the best model (one call), but measure it.
- **Show the user the estimated cost** before starting, and keep the monthly budget warning.
- **Target:** a typical 30-minute interview under ~$0.25.

## 2. Every AI action returns HTTP 500
**Update (2026-11-20):** confirmed to be caused by #3. The same build works on another machine.

**Problem:** resume upload, and starting an interview, both give a 500.

**Notes so far:**
- Could be linked to #3 below. If the engine starts on old code with a database migrated by newer code, things break. Check after fixing #3.
- Reproduce with the backend log open (`~/Library/Application Support/AIJobPrep/logs/backend.log`) to get the traceback.
- Suspects:
  - provider/key problems surfacing as 500 instead of a friendly 502/400;
  - a model id no longer valid;
  - the hosted-mode changes to `deps.py` (`get_secrets`/`get_providers` now depend on the user);
  - the new `user_id` argument on `record_usage`.
- Fix the cause and **add a test** that a provider error never becomes a bare 500.

## 3. Desktop app engine won't start after updating to v0.3.0 ("exit status: 3")
**Found so far:**
- The log says `alembic ... Can't locate revision identified by 'a8d4e1f6c3b2'`.
- The **database is already at the newest revision** (0010, auth_attempts). Most likely the dev backend migrated it: `uv run jobprep` uses the same default data folder as the desktop app. The installed app is 0.3.0, and its bundle has migrations up to 0010.
- **The engine venv still has the 0.2.0 package** (`runtime/venv/.../ai_job_prep_backend-0.2.0.dist-info`, migrations only up to 0006).
- The launcher's `uv sync --frozen --no-dev --no-editable` dry run says **"Would make no changes"**: uv doesn't reinstall our own package even though its version and source changed. The `cache-keys` added in PR #51 didn't help here.

**To do:**
- Find out why uv treats the installed local package as fresh.
- Likely fix: have the launcher run `uv sync ... --reinstall-package ai-job-prep-backend` (cheap: it's only our code), or compare the bundled version with the installed one and reinstall when they differ.
- Ship as **v0.3.1**, since anyone updating from 0.2.0 hits this.
- **Prevent it happening again:** keep dev data separate from the installed app (a different data dir for dev, e.g. `JOBPREP_DATA_DIR` in `.claude/launch.json`/README), and add a clear error when the database is newer than the code ("this data was created by a newer version").


## 4. Make the interviewer feel less "AI" (from the owner)
- Push back a little more on what the candidate says (challenge claims, ask "why not X?", probe vague answers).
- React more to the actual answer (reference specifics, brief human reactions) instead of moving straight to the next scripted question.
- Lives mostly in `personas/base_interviewer.md` plus the plan prompt. Check it's not just more verbose.

## 5. Faster voice turn-around (from the owner)
**Problem:** after a 2-minute answer there's about a minute of transcription. Then the AI answers, and it takes another ~30 s before speech starts.

**Ideas:**
- **Transcribe while the user speaks:** chunk the recording (e.g. every 10–20 s, on pauses) and transcribe chunks in the background, so only the last few seconds remain when they stop.
- **Start speaking sooner:** speak the first sentence as soon as it's complete, not after the whole reply is generated.
  - Check the pipeline: the LLM stream → sentence events → the TTS queue. The ~30 s may be the model's thinking time (adaptive thinking / effort on the live interviewer) or the first-sentence TTS latency.
  - Measure each stage.
  - Consider a lower effort and a faster model for live turns, and a shorter first sentence.

## 6. Video-call layout (from the owner)
- **Voice mode should look like a Zoom-style call** (reference screenshot in chat):
  - the interviewer as a large tile with a name label and an avatar;
  - the candidate's own tile ("You") at the bottom;
  - a bottom control bar: mic, captions, end call, etc.;
  - a speaking indicator on the active tile.
- **Text mode uses the same layout**, with the conversation in a call-style "meeting chat" side panel instead of the messaging-app view.
- Coding and system design keep the editor/whiteboard as the main stage, with small call tiles.

## 7. Don't repeat the same questions for the same job (from the owner)
**Problem:** practising the same job again gets nearly the same questions.

**Goal:** variety without making every question new (repetition is useful practice, but it shouldn't become memorisation).

**Ideas:**
- Pass the questions asked in recent interviews for this job to the planner, with "reuse at most N, cover different competencies".
- Rotate focus competencies.
- Vary the angle (a different project from the resume, a different scenario).
