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
Voice choice, speaking speed, captions on/off, push-to-talk vs auto-detect, "type instead" mode.

## Borrowed ideas
VoiceMode (MIT) already does mic capture + whisper.cpp + webrtcvad/silero VAD + Kokoro. Study `voice_mode/` there before building ours. → [[TTS Repo Evaluation]]
