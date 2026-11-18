# System Design Interviews

Back to [[00 - Project Home]] · Status: **Built** (2026-11-18) · Related: [[Code Editor]], [[Scoring and Reports]], [[Interview Flow]]

## What the candidate gets
- A new interview type, **System design** (30 minutes or more). It has a short intro, then about 70% of the time on one open-ended prompt, then the candidate's questions.
- **The prompt** is shown on screen: a title and 1–3 open sentences with no numbers, so the candidate has to ask.
- **A shared whiteboard** ([Excalidraw](https://github.com/excalidraw/excalidraw), MIT, `@excalidraw/excalidraw@0.18.1`).
  - The board is sent with each answer whenever it changed, or on its own with **Send whiteboard update**.
  - Unsent work survives a reload (localStorage), and the last shared board is restored from history.
- **Voice** uses click-to-talk, as in coding, because hands-free listening cuts people off while they draw.
- **The report** has a *System design* score group and *Your final whiteboard* (read-only).

## Prompts (`backend/src/jobprep/design/`)
- **Bank:** 15 classic prompts in our own words (URL shortener, rate limiter, news feed, chat, notifications, crawler, autocomplete, file sync, ride-hailing, video, KV store, payments, ticketing, metrics…). Each has private `requirements`, `scale`, `core_components`, `deep_dives` and `pitfalls`. Difficulty is easy, medium, hard or "any". Every difficulty has at least 3 prompts.
- **Style** reuses Mix / Classic / Tailored, like coding.
  - **Classic:** the planner picks a catalog id that fits the company.
  - **Tailored:** the planner writes an original prompt from the job notes.
  - **Mix:** alternates, using only the user's previous *design* interviews (coding problems are tracked separately through `problem.kind`).
  - A thin or invalid tailored prompt, or an unknown or repeated classic id, falls back to an unused bank prompt.
- The interviewer's plan contains the full prompt, including the private fields. Unlike coding, there are no hidden tests to protect. The candidate only gets `kind`, `id`, `title`, `prompt`, `source` and `tags`.

## How the model "sees" the board (`design/diagram.py`)
- **What's stored:** the browser sends the live Excalidraw elements. The server drops deleted elements, embeds, iframes and images, and clears `link`. It caps scenes at 600 elements / 400 KB. The result is stored on the turn (`interview_turns.diagram`, migration 0008) only when it changed.
- **What the model gets:** a `[Whiteboard: N box(es), M connection(s)]` block listing labelled boxes (with ellipse/diamond noted), arrows with direction and labels (using Excalidraw's bindings), frames as groups, free-text notes, and a count of freehand strokes.
  - It's deterministic, so replayed history stays cache-stable.
  - Unlabelled shapes become "unlabeled rectangle 1", and duplicate labels get "#2".
- **Why text and not an image:** it's cheaper, works with local models (Free mode), and keeps the prompt cacheable. Layout and colour are lost, which the persona tells the interviewer. A PNG for vision models could be added later if the text proves too lossy.

## Interviewer and grading
- `base_interviewer.md` has a new **System design** section:
  - give the prompt briefly and don't volunteer requirements;
  - let the candidate drive (requirements → estimates → API/data → high-level → deep dives);
  - react to the board by label;
  - use the private deep dives one at a time;
  - never design it for them.
- **Rubric v3** (system design only) is the `design` group:
  - requirements & scope
  - estimation
  - high-level design (×1.5)
  - data model & APIs
  - scaling & reliability (×1.5)
  - trade-offs (×1.5)
  - driving the discussion
- v1 and v2 scores stay comparable among themselves.
- The grader gets the `<design_prompt>` (private expectations as a guide, "not a checklist") and the whiteboard blocks in the transcript.

## Fonts and the CSP
- **Self-hosted fonts:** Excalidraw normally loads its hand-drawn fonts from esm.sh. We serve them from `/excalidraw-assets/fonts/` (a Vite plugin copies them at build time and serves them in dev). That's 480 KB; the 12 MB CJK font (Xiaolai) is left out.
- **The asset path is set early:** `window.EXCALIDRAW_ASSET_PATH` must be set before the lazy Excalidraw chunk evaluates, so it's set in `main.tsx`. Setting it inside the whiteboard module was too late, and every font went to the CDN.
- **The CDN fallback is removed:** Excalidraw always adds an esm.sh fallback to each font face. That produced about 230 CSP errors and would hit the CDN in dev (no CSP there). A tiny `FontFace` wrapper in `whiteboard/assetPath.ts` drops those URLs, so CJK text falls back to a system font.
- **Load cost:** the whiteboard chunk is about 344 KB gzipped and lazy-loaded only for design interviews and reports.

## Verified (2026-11-18)
- **Backend:** 7 new tests covering description and sanitizing, the full flow (prompt shown without private fields, board stored only on change, code ignored, board-only update, grading with v3 and `final_diagram`), classic rotation and tailored fallback. 153 tests in total.
- **Frontend:** 2 new tests (board sent only when changed, deleted elements dropped, restore). 21 in total.
- **Production build** served by the backend under the CSP, in demo mode:
  - drew two labelled boxes and an arrow; the hand-drawn font loaded **from our origin only**;
  - unsent work survived a reload;
  - sending gave "Shared whiteboard (2 boxes, 1 connection)";
  - the stored real Excalidraw elements described as `"API Gateway" -> "Postgres"`;
  - the report showed the System design group (rubric v3) and the read-only final board;
  - no CSP errors after the fix.
- **Fixed in passing:** reports never showed the **coding** score group (it was missing from the group list since v0.2.0), and Progress had no Coding filter.
