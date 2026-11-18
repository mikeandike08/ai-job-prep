# Voice Pipeline

Back to [[00 - Project Home]] · Part of [[Architecture Overview]]

## Pieces
- **TTS:** Kokoro-FastAPI, `POST /v1/audio/speech` (OpenAI-compatible), `stream: true`, voice e.g. `af_heart` / `am_michael`. → [[ADR-001 TTS Engine]]
- **STT:** local Whisper behind an OpenAI-compatible endpoint. → [[ADR-004 Speech to Text]]
- **End-of-turn:** voice-activity detection (VAD) + a manual "done" button.

## Latency budget (target: interviewer starts speaking < ~2 s after the user stops)
| Step | Target |
|---|---|
| VAD decides user is done (silence window) | ~0.8–1.2 s |
| Whisper transcribes | < 0.5 s on GPU / Apple Silicon |
| Claude first sentence (streaming) | ~0.5–1 s |
| Kokoro first audio chunk | < 0.3 s |

**Trick:** don't wait for Claude's full reply. Split the stream into sentences and send each to Kokoro as soon as it completes; play chunks in order.

## Rules for spoken output
Interviewer replies are *spoken*, so `base_interviewer.md` must enforce: no markdown, no lists, no code blocks, short sentences, one question at a time. When code must be shown (technical), it goes to the editor panel as text, not into speech.

## User settings
Voice choice, speaking speed, captions on/off, push-to-talk vs auto-detect, "type instead" mode. **Review before sending** (off by default): each spoken answer lands in the composer to fix, then "Send" (with its recording) or "Record again". Hands-free listening pauses while a transcript is under review.

## As built (M3, 2026-11-18)
- **TTS:** the backend's `KokoroService` (`jobprep/voice/kokoro.py`) installs Kokoro-FastAPI (pinned tag), starts it on demand on `127.0.0.1:8880`, health-checks it, and stops it when the backend exits. The browser gets sentences over the interview WebSocket and calls `POST /api/voice/speak` per sentence. It **prefetches the next sentence while the current one plays**, so there are no gaps.
- **STT:** `WhisperTranscriber` (faster-whisper `small.en`, int8, in-process, worker thread). The browser records one answer with `MediaRecorder` (webm/opus) and posts it to `/api/interviews/{id}/transcribe`. The returned text is sent as the answer.
- **End of turn:** **hands-free** mode starts listening after the interviewer finishes speaking. It stops after **2.2 s of silence**, but only once speech has been heard, because people pause to think. **Click-to-answer** mode uses a button plus "I'm done". A 4-minute cap applies. "Type instead" is available at any time.
- **Vocabulary hint:** Whisper's `initial_prompt` is built from resume skills, then job-note terms, then common SWE terms, **capped at 25 terms**, because long hints measurably dilute the bias.
- **Recordings:** opt-in per interview (default comes from settings). Stored in `<app data>/recordings/<interview>/`. The answer carries an `audio_ref`, which the server only accepts as a bare file name that exists in that interview's folder.
- **Captions:** can be turned off, so you only hear the interviewer, which is closer to a real call.

### Known gaps / to check
- **Not tested with a real human voice.** This pane has no microphone access. Transcription was tested with Kokoro-generated speech: "p95 latency by 40%" came back perfect, but **"Redis" spoken by Kokoro came back as "Riddies"** whatever the hint, so judge real voices before tuning further. Options if it's a problem: review-before-sending (now built, opt-in in Settings → Voice), fuzzy-correct against the term list, or use the `medium.en` model.
- No barge-in yet (talking over the interviewer). That's in M4.
- Windows is untested for voice. Kokoro there runs on CPU unless we add CUDA detection.

## Borrowed ideas
VoiceMode (MIT) already does mic capture + whisper.cpp + webrtcvad/silero VAD + Kokoro. Study `voice_mode/` there before building ours. → [[TTS Repo Evaluation]]
