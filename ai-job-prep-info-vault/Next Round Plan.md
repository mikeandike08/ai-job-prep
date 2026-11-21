# Next round plan (2026-11-20)

Back to [[00 - Project Home]] · Covers items 4–7 of [[To Do Today]] (items 1–3 shipped in v0.3.1).

## Recommended order
| # | Work | Size | Why this order |
|---|---|---|---|
| A | **Measure voice latency**, then fix the biggest stage (item 5) | 1–2 days | It's the worst part of the experience, and the numbers decide the fix |
| B | **Question variety** (item 7) | ½ day | Small, cheap, and independent |
| C | **A more human interviewer** (item 4) | 1 day | Mostly prompt work plus a small eval |
| D | **Call-style layout** (item 6) | 2–3 days | Biggest change; easier once A has settled the voice flow |

B and C don't touch the same files as A or D, so they can run in parallel.

---

## A. Faster voice turn-around (item 5) — A2 and A3 built 2026-11-20
**Today:** you talk for 2 minutes → about 1 minute of transcription → the AI answers → about 30 s more before speech starts.

### A1. Measure first (half a day)
- **Timestamp every stage** of a voice turn: mic stop → transcript ready → answer sent → first text from the AI → first full sentence → first audio playing.
- **Log them** in the browser console and to `backend.log` (debug only).
- **Run 3 real turns** to see which stage dominates. My guess, to confirm:
  - **Transcription:** CPU Whisper `small.en` processes the whole clip only after you stop.
  - **Before the first word:** Opus 5.5 always thinks before answering (it can't be turned off; effort is already `low`).
  - **First audio:** Kokoro starts cold for the first sentence.

### A2. Transcribe while you speak (the big win)
- **Capture raw audio** instead of the compressed recording: 16 kHz mono through an AudioWorklet.
- **Cut at natural pauses** (≥ 0.7 s of silence, reusing the existing level meter) and send each finished segment for transcription straight away:
  - **desktop/Docker:** a new `transcribe-segment` call on the server;
  - **hosted:** the browser voice worker.
- **When you stop,** only the last few seconds are left to transcribe. **Target:** text ready in under 2 s after you stop, however long the answer.
- **Bonus:** show your own words as live captions while you talk (and they feed "review before sending").
- **Saved recordings** (desktop option): build the WAV from the same raw audio.
- **Tests:** segmenting logic with synthetic audio; joining segments in order; the server endpoint.

### A3. Speak sooner
- **Warm up the voice** when the room opens: one silent phrase, so the first real sentence isn't a cold start.
- **Speak a long first sentence in pieces,** starting at the first comma or clause, so audio begins within about 1 s of the first text.
- **Check caching:** confirm prompt-cache reads from turn 2 onward (they make every turn faster as well as cheaper).

**Target:** under 3 s from you stopping to the interviewer starting to speak.

---

## B. Don't repeat the same questions (item 7) — built 2026-11-20
- **What the planner gets:** questions from up to the last 3 interviews for **the same job**, plus the last 3 at **the same company**. That's the interviewer's questions from the transcripts (lines ending in "?", capped at about 40) plus the planned focus areas.
- **New planner rules:**
  - "Avoid repeating these. You may revisit at most about 1 in 4, reworded."
  - Prefer revisiting questions where the candidate scored low (taken from that report's improvements), so repeats are deliberate practice, not memorisation.
  - Rotate the focus competencies, and pick a **different resume project** than last time.
- **Cost:** a few hundred extra input tokens on the plan call only.
- **Tests:** the planner request contains the previous questions and focus areas for the same job/company and not for other users or companies; the first interview has none.

---

## C. A more human interviewer (item 4) — built 2026-11-20
**Prompt changes** (`base_interviewer.md` and the plan):
- **React first, specifically.** Before the next question, give one short reaction tied to something they actually said ("Cutting p95 by 40% with just a cache is a lot. What was the hit rate?"). Generic praise ("Great answer") is fine now and then, but never the default.
- **Push back** at least once per main question when there's a gap:
  - question an assumption, or ask "why not X?";
  - ask for the number, or what they'd do differently;
  - play devil's advocate on a trade-off.
- **Scale it with difficulty:** gentle at *easy*, firm at *medium*, sceptical at *hard*.
- **Vary rhythm and wording:** acknowledgments shouldn't repeat, it's fine to occasionally follow a tangent the candidate opened, and keep answers short so it feels like a conversation.
- **Plan:** for each main question the plan notes the likely "pressure points" to probe, so follow-ups are pointed rather than generic.

**Generic praise** like "Great answer" is allowed occasionally but must not be the default reaction. No eval (owner's call).

---

## D. Call-style layout (item 6) — built 2026-11-20
Based on the reference screenshot (a Zoom-style meeting).
- **Main stage:** the interviewer tile, large, with an avatar, a name label ("Sam · Interviewer") and a **speaking ring** that moves with the voice's actual loudness.
- **Your tile** at the bottom (or picture-in-picture): your initials or photo, a "You" label, and a **mic level ring** while you talk.
- **Control bar:** Mic (start/stop answering, mute), Captions, Chat (toggle the side panel), Voice on/off, and a red **End** button.
- **Captions** at the bottom of the stage: the interviewer's live words, and yours while you speak (from A2).
- **Meeting chat panel** on the right: the transcript as chat bubbles. In **text mode** it's where you type, with the same call layout, as you asked.
- **Coding and system design:** the editor or whiteboard becomes the main stage, and the interviewer and you shrink to small tiles above it.
- **Phones:** tiles stack, and the chat becomes a drawer.
- **Code health:** split `InterviewRoom.tsx` (≈750 lines) into hooks (`useInterviewSocket`, `useVoiceTurn`) and layout pieces (`CallStage`, `ParticipantTile`, `ControlBar`, `MeetingChat`), keeping the existing behaviour tests passing.
- **Accessibility:** the chat stays a live region, controls are labelled buttons, and the speaking indicator never relies on colour alone.

---

## Decisions (owner, 2026-11-20)
- **A:** the AI's reply arrives about 2 s after transcription, so **transcription is the bottleneck**. No model change; focus on A2 (transcribe while speaking), plus the cheap TTS warm-up and first-clause wins.
- **C:** phrases like "Great answer" are allowed (people say them), just **not as the default**. **No eval / test set.**
- **D:** approved as planned. **Initials badges** for the interviewer and the candidate, plus an **optional webcam self-view** (local only for now; recording yourself may come later, so keep the video stream reusable).
- **Answers to the questions below:** 1: stay on Opus. 2: initials. 3: optional webcam. 4: yes. 5: yes.

## Questions for you (answered above)
1. **Live-interviewer model:** OK to move live turns to **Sonnet 5.5** (faster replies, about half the cost; research and grading stay on Opus)? Or try **Haiku 5.5** for maximum speed?
2. **Interviewer avatar:** an illustrated character, an initials badge, or a realistic photo-style face? (No real people's photos.)
3. **Your tile:** just your initials and a mic ring, or an optional **webcam self-view** (local only, never recorded or uploaded)?
4. **Pushback:** is "firm at medium, sceptical at hard" the right level?
5. **Question repeats:** is "at most about 1 in 4 revisited, weakest first" the right balance?


## As built: call layout (2026-11-20)
- **Components** in `frontend/src/components/call/`:
  - `ParticipantTile`: an initials badge with a stable colour per name, or webcam video (mirrored); a name chip; a speaking ring with a dot, also announced in the accessible name.
  - `CallButton` and line icons;
  - `MeetingChat`: the transcript plus the typing box;
  - `useCamera`: optional self-view, off by default, remembers your choice, local only, and keeps one stream so a future "record yourself" feature can reuse it.
- **Standard interviews:** the interviewer is a large tile, you're picture-in-picture, live captions sit on the stage (the interviewer's words, or yours while you talk), and the chat panel is on the right. On phones it stacks.
- **Coding / design:** the editor or whiteboard is the stage, with a strip of small tiles above it.
- **Control bar:** Start answering / I'm done, Voice, Captions, Camera, Chat, and a red End interview.
- **Interviewer name:** it comes from the plan. The server sends `{"type": "interviewer", "name": ...}` once planned, and `InterviewOut.interviewer_name` carries it on reload (the rest of the plan stays private).
- **Checked in the browser:** voice mode (speaking ring, captions), text mode, coding, phone width with no sideways scroll, and the blocked-camera message. Real mic and camera weren't available in the pane.
