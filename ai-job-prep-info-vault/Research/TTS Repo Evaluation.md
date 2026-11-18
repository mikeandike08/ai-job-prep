# TTS Repo Evaluation

Back to [[00 - Project Home]] · Decision: [[ADR-001 TTS Engine]]

Evaluated 2026-11-17 by cloning each repo and reading the README + source.

| | **Kokoro-FastAPI** | **VoiceMode** | **AgentVibes** |
|---|---|---|---|
| Repo | remsky/Kokoro-FastAPI | mbailey/voicemode | paulpreibisch/AgentVibes |
| What it is | Dockerized HTTP server around the Kokoro-82M TTS model | MCP server / Claude Code plugin for talking to Claude Code by voice | Claude Code *hooks* that narrate when an agent starts/finishes a task |
| Language | Python (FastAPI) | Python | JS + bash scripts |
| License | Apache-2.0 | MIT | Apache-2.0 |
| Stars / activity | ~5.7k, active (Nov 2026) | ~1.5k, active (Nov 2026) | ~160, active (Oct 2026) |
| Interface | **OpenAI-compatible `POST /v1/audio/speech`**, streaming, websockets (OpenAI realtime, ElevenLabs, Cartesia compatible) | MCP tool `converse` invoked *by Claude Code* | Shell hooks inside `.claude/hooks/` |
| Formats | mp3, opus, aac, flac, wav, pcm | uses Kokoro / OpenAI under the hood | Piper, Kokoro, ElevenLabs, OS voices |
| Extras | word-level timestamps (captions), SSML, voice mixing, ~60+ voices (US/UK, m/f) | Whisper.cpp STT, VAD (webrtcvad / silero), silence detection | per-agent voices, audio effects, remote SSH receiver |
| Runs on | Docker CPU/NVIDIA/ROCm; Apple Silicon via `uv` (MPS) | macOS/Linux/Windows | needs bash 5 on macOS |

## Verdict
- **Kokoro-FastAPI — use it.** It is a *service* with a clean HTTP API, which is exactly what an app needs. Local, free, good quality, streaming so the interviewer starts talking quickly, and OpenAI-compatible, so we could swap in a cloud TTS later without changing our code.
- **VoiceMode — don't depend on it, borrow from it.** It is built for *Claude Code* to drive a voice conversation; its loop assumes Claude Code is the host, not our app. But it solved the same problems we have: microphone capture, **voice-activity detection / end-of-turn detection**, and running **Whisper.cpp** locally. It actually uses Kokoro for TTS itself. MIT licensed — we can study or reuse its STT/VAD pieces with attribution. → [[ADR-004 Speech to Text]]
- **AgentVibes — not a fit.** It narrates coding-agent events through Claude Code hooks. No API for an app to call, and it's tied to the Claude Code / BMAD workflow.

Related: [[Voice Pipeline]]
