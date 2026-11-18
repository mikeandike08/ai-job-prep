# ADR-006: LLM Provider Layer (Claude now, free local mode later)

Back to [[00 - Project Home]] · Status: **Accepted** (2026-11-17). The owner said "yes, let's expand this."

## Context
Claude is the only provider for v1 ([[ADR-002 Claude Auth Model]]). The owner wants a path to a **free** option. Local models through **Ollama** are the free, private choice. Free cloud tiers are rejected because some may train on resumes. → [[Cost and Free Model Options]]

## Decision
Every LLM call in the backend goes through one small interface. App code never imports the `anthropic` SDK directly, only `backend/llm/`.

### The interface (Python, sketch)
```python
class LLMProvider(Protocol):
    name: str                                   # "anthropic" | "ollama"
    capabilities: Capabilities                  # see below

    async def stream_chat(self, req: ChatRequest) -> AsyncIterator[ChatEvent]: ...
    async def complete_json(self, req: ChatRequest, schema: type[BaseModel]) -> BaseModel: ...
    async def list_models(self) -> list[ModelInfo]: ...
    async def check_ready(self) -> HealthStatus: ...   # key valid / Ollama running + model pulled

@dataclass
class Capabilities:
    web_search: bool        # Claude: yes (server tool). Ollama: no
    pdf_input: bool         # Claude: yes (document blocks). Ollama: no → we extract text first
    prompt_caching: bool    # Claude: yes. Ollama: n/a (local)
    structured_output: bool # Claude: yes. Ollama: yes (JSON-schema `format`), less reliable
    reports_cost: bool      # Claude: yes (usage → $). Ollama: $0
```
- `ChatRequest` holds: system parts (each can be marked cacheable), messages, max tokens, effort hint, and optional tools.
- `ChatEvent` is a text delta, a sentence boundary (for TTS), usage, or done/stop-reason. Each provider maps its own stream into these events.
- **The app checks capabilities, never provider names.** For example, the persona builder does `if provider.capabilities.web_search:` and otherwise falls back to JD-only.

### Per-task routing
The four LLM tasks have different needs, so each gets its own provider + model setting (`settings.task_models`):

| Task | Needs | Default (Anthropic) | Free mode (Ollama) |
|---|---|---|---|
| `resume_parse` | accuracy, runs once | top model | local model (text extracted first) |
| `persona_build` | web search, writing | top model + web search | local, JD only |
| `interviewer_turn` | **low latency**, good follow-ups | user's choice (cheaper is fine) | local |
| `grade_report` | **consistency**, judgement | top model | local, with a ⚠️ "scores less reliable" note |

The user can mix providers, e.g. a local interviewer with Claude grading. That gives near-free interviews while keeping comparable scores.

### Implementations
1. **`AnthropicProvider`** (M1): `anthropic` SDK, streaming, prompt caching on the persona + resume prefix, web search server tool, structured outputs for parsing and grading, `refusal`/`max_tokens` handling, usage → `llm_usage` table with cost.
2. **`OllamaProvider`** (M1, moved up 2026-11-17): Ollama's local HTTP API, JSON-schema `format` for structured output, and a model picker that lists pulled models. Recommended models depend on RAM. Setup checks that Ollama is installed, running, and has the model pulled.
3. A `FakeProvider` for tests that replays recorded responses, so the test suite doesn't cost money.

### Keeping scores honest across providers
Every report stores `provider` + `model` + `rubric_version`. The progress chart groups or flags scores from different graders, so a jump caused by switching to a local grader isn't mistaken for real progress. → [[Scoring and Reports]]

### Free-mode caveats (shown in the UI)
- Weaker follow-up questions and less consistent grading.
- No company web research.
- Needs about 16 GB+ RAM, and more for bigger models. It competes with Kokoro and Whisper for the CPU/GPU, so latency may suffer on laptops.
- Works on macOS (Apple Silicon is best) and Windows (an NVIDIA GPU helps).

## Consequences
- A little more code up front (the interface plus one adapter) in exchange for a free mode, easier testing, and room for more providers.
- Provider-specific features (caching, web search) live behind capabilities, so nothing breaks when they're missing.

How it works for the user (presets, hardware, setup): [[Free Mode]]

Related: [[Claude Integration]], [[Architecture Overview]]
