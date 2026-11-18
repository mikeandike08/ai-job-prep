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

## Amendment (2026-11-18): faster-whisper, in-process
While installing for M3, I chose **faster-whisper running inside the backend** over a separate whisper.cpp / OpenAI-compatible server:
- `pip`/`uv` install works on both macOS and Windows with no compiler. The dev Mac has no Homebrew, so whisper.cpp would mean building it ourselves.
- It decodes the browser's webm/opus audio itself through bundled PyAV, so there's no system ffmpeg to install.
- It's one less process to start, health-check and keep alive.
- The trade-off: on macOS it runs on the CPU (CTranslate2 has no Metal backend). On an Apple M-series chip, `small.en` with int8 is still fast enough for short answers. If it isn't, `mlx-whisper` can be added later as an Apple-only engine behind the same interface.
- Default model is **`small.en`** (~480 MB) for accuracy on technical terms. `base.en` is the faster fallback. Models are stored in `<app data>/models/whisper/`.

See [[Voice Pipeline]], [[TTS Repo Evaluation]].
