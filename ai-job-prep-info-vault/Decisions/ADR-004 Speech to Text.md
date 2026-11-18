# ADR-004: Speech-to-Text — Local Whisper

Back to [[00 - Project Home]] · Status: **Accepted** (2026-11-17)

## Context
The owner asked for TTS. But for the interview to feel real, the user must **answer out loud**, which needs **STT** (speech-to-text) and **end-of-turn detection** (knowing when the user finished answering).

## Options
| Option | Pros | Cons |
|---|---|---|
| **Local Whisper** (whisper.cpp or faster-whisper behind an OpenAI-compatible server) | Free, private, accurate, same "local sidecar" pattern as Kokoro | Another service; slower on CPU-only machines |
| Browser Web Speech API | Zero setup | Quality/availability varies by browser; Chrome sends audio to Google |
| Cloud STT (OpenAI, Deepgram…) | Fast, accurate | Second API key + vendor; owner wants Claude-only |

## Decision (proposed)
Local Whisper via an OpenAI-compatible server, plus **voice-activity detection** for end-of-turn. VoiceMode (MIT) already solves this with whisper.cpp + webrtcvad/silero — reuse its approach. Always offer a **"type instead"** fallback and a **push-to-talk / "I'm done"** button, because silence detection misfires when people pause to think (which candidates do a lot).

See [[Voice Pipeline]], [[TTS Repo Evaluation]].
