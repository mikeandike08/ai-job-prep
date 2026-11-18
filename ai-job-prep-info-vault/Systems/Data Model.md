# Data Model (SQLite, draft)

Back to [[00 - Project Home]] · Part of [[Architecture Overview]] · Database decision: [[ADR-005 SQLite]]

There is a **single local user** for now, with accounts possible later. A `users` table and `user_id` on every owned row exist from the start so that adding multi-user later is cheap.

`JSON` = SQLAlchemy `JSON`, which becomes JSONB on Postgres later. IDs are UUIDs stored as text.

```
users            id, name, created_at
resumes          id, user_id, file_name, file_path, extracted_text TEXT,
                 parsed_profile JSON, is_active, created_at
jobs             id, user_id, company, role_title, description TEXT,
                 description_hash, created_at
personas         id, job_id, base_version, content_md TEXT,
                 research_sources JSON,          -- URLs from web search
                 provider, model, user_edited BOOL, created_at
                                                 -- [[Interviewer Personas]]
interviews       id, user_id, job_id, resume_id, persona_id,
                 type (behavioral|technical|both),
                 difficulty (easy|medium|hard),
                 planned_minutes (15|30|45|60),
                 status (setup|live|completed|abandoned),
                 record_audio BOOL, plan JSON,
                 started_at, ended_at, provider, model, cost_usd
interview_turns  id, interview_id, seq, speaker (interviewer|candidate),
                 text, audio_path NULL, created_at
                 -- code_snapshot added when the in-app editor ships
reports          id, interview_id, rubric_version, overall_score,
                 scores JSON (per dimension), strengths JSON,
                 improvements JSON, summary_md TEXT,
                 provider, model, partial BOOL, created_at
llm_usage        id, interview_id NULL, task, provider, model,
                 input_tokens, output_tokens, cache_read_tokens, cache_write_tokens,
                 web_searches, cost_usd, created_at
settings         user_id, voice, speech_speed, stt_mode, record_audio_default,
                 task_models JSON,   -- per-task provider/model, see [[ADR-006 LLM Provider Layer]]
                 ...
```

- **No API key in the database.** It lives in the OS keychain (macOS Keychain or Windows Credential Manager through `keyring`). → [[ADR-002 Claude Auth Model]]
- `rubric_version`, `provider` and `model` on reports let progress charts flag scores that aren't comparable. → [[Scoring and Reports]]
- **Audio recordings are opt-in per interview** (owner, 2026-11-17). The default comes from settings, and files are stored next to the DB in `recordings/`. Deleting an interview deletes its audio.
- **Implemented in M0:** `backend/src/jobprep/db/models.py`, with migration `0001_initial_schema`. The settings table also has `task_models` overrides; defaults are in `jobprep/llm/routing.py`.
- `llm_usage` makes "cost per interview" and Team-credit tracking possible.
