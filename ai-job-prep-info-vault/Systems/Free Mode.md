# Free Mode (local models via Ollama)

Back to [[00 - Project Home]] · Design: [[ADR-006 LLM Provider Layer]] · Costs: [[Cost and Free Model Options]] · Milestone: **M1** in [[Roadmap]] (moved up 2026-11-17)

## The idea in one line
Instead of sending prompts to Claude over the internet, the backend sends them to **Ollama**, a free program that runs open-weight models on the user's own computer. Nothing is billed, and nothing leaves the machine.

## How it works end to end
```
Frontend ──► FastAPI backend ──► LLM provider layer
                                   ├─ AnthropicProvider ──► api.anthropic.com   (paid / Team credit)
                                   └─ OllamaProvider   ──► http://localhost:11434 (free, local)
                                                             └─ Ollama runs e.g. a Qwen / Llama / gpt-oss model
```
1. **One-time install.** The user installs Ollama from ollama.com (macOS app or Windows installer). It runs in the background as a local server on port **11434**.
2. **Detect.** Our setup screen calls `localhost:11434`. If Ollama isn't there, we show install instructions and a "Check again" button.
3. **Pick a model.** We read the machine's RAM and GPU and suggest a size (table below). The user clicks **Download**, and the backend asks Ollama to pull it (`/api/pull`) with a progress bar. This is a one-time download of several GB.
4. **Choose a preset** in Settings (below). This fills in `task_models` for the four tasks.
5. **Use it.** The backend's `OllamaProvider` calls Ollama's `/api/chat`. It streams for interviewer turns and passes a JSON schema in `format` for parsing and grading. The rest of the app doesn't know or care which provider answered.

## Presets
| Preset | Resume parse | Persona build | Interviewer turns | Grading | ≈ Cost / interview |
|---|---|---|---|---|---|
| **Best** | Claude | Claude + web search | Claude | Claude | ~$0.25–0.50 (free on Team credit) |
| **Hybrid** (recommended for free-ish) | Claude (once per resume) | Claude + web search (once per job) | **Local** | Claude | ~$0.10–0.20, since most tokens are in the live turns |
| **Free** | Local | Local, JD only | Local | Local ⚠️ | **$0** |

Hybrid keeps the parts where quality matters most (company research and consistent grading) on Claude, and moves the high-volume, repetitive part (the conversation) to the local model. All figures are estimates until M1 measures them.

## What changes for each task in Free mode
| Task | With Claude | With a local model |
|---|---|---|
| Resume parse | PDF sent directly | We extract text first (pypdf / python-docx), then the local model fills a JSON schema |
| Persona build | Web search on the company | **No web search.** Built from the JD only. Optional "paste notes about the company" box to make up for it |
| Interviewer turns | Streaming, prompt caching | Streaming. No billed caching, but Ollama can reuse the already-processed prompt while the model stays loaded (we set `keep_alive` for the length of the interview) |
| Grading | Structured output, consistent | JSON schema with temperature 0. **Less consistent.** Reports are tagged with the grader model, and the progress chart doesn't mix graders → [[Scoring and Reports]] |

## Hardware guide (verify at implementation time — local models change monthly)
| Machine | Suggested size | Examples as of late 2026 | Experience |
|---|---|---|---|
| 8 GB RAM | — | — | Not recommended; use Hybrid or Best |
| 16 GB RAM / Apple Silicon | ~8–14B parameters (Q4) | Qwen3 14B, Llama 3.1 8B, gpt-oss 20B | Usable; follow-ups noticeably weaker than Claude |
| 32 GB+ RAM / Apple Silicon, or NVIDIA 16 GB+ VRAM | ~27–30B (Q4) | Qwen 3.x 27B class | Good; closest to Claude for conversation |
| Windows laptop, CPU only | small models only | — | Likely too slow for voice; use Hybrid |

The model list should live in a config file, not in code, so we can update recommendations without a release.

## Sharing the machine with voice
In voice mode, three models run at once: the LLM, Whisper (STT) and Kokoro (TTS). Kokoro is small (82M params). Whisper is about 1–2 GB depending on model size. The LLM is the big one. The setup screen should add these up and warn if the total doesn't fit. Our latency target (interviewer speaks less than ~2 s after the user stops) is realistic on Apple Silicon or an NVIDIA GPU, and not on CPU-only machines.

## Honest caveats (shown in the UI when Free is selected)
- Follow-up questions are shallower, and the interviewer is more likely to repeat itself or drift.
- No company research.
- Grades are less consistent and shouldn't be compared with Claude-graded sessions.
- Needs disk space (5–20 GB per model) and a decent machine.

## As built (M1, 2026-11-18)
- `backend/src/jobprep/llm/ollama_provider.py` uses Ollama's native API (`/api/chat` NDJSON streaming, `/api/tags`, `/api/pull`). Structured output passes the JSON schema in `format` and also in the prompt, with one retry on invalid JSON. `keep_alive` is 60 min so the model stays loaded for the whole interview. `think: false`.
- Presets live in `jobprep/llm/routing.py`. **Hybrid runs `interview_plan` + `interviewer_turn` locally**, while resume parsing, persona research and grading stay on Claude.
- Suggested models live in `jobprep/llm/local_models.json` (RAM tiers). The default for 16 GB is `qwen3:8b`, which leaves room for voice later. Tags still need checking against ollama.com/library.
- Settings → **AI mode** has Best / Hybrid / Free cards, shows whether Ollama is running, offers one-click model downloads with progress, and lets you pick the local model.
- **Not yet tested against a real Ollama.** Tests use a mocked Ollama server.

## Considered and rejected
- **Free cloud tiers** (Gemini, Groq, OpenRouter `:free`): some may use prompts for training, which is a problem for resumes. Their daily caps also change often. → [[Cost and Free Model Options]]
- **Our own web scraping for company research in Free mode:** fragile, and raises terms-of-service concerns. The "paste company notes" box is simpler.
