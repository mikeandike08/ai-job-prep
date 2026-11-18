# Claude Integration

Back to [[00 - Project Home]] · Part of [[Architecture Overview]] · Auth: [[ADR-002 Claude Auth Model]]

## How we call Claude
The official **Python** `anthropic` SDK calls the Messages API from the FastAPI backend. **No MCP is needed** for the core app. It is wrapped as the `AnthropicProvider` behind [[ADR-006 LLM Provider Layer]], and app code never imports the SDK directly.

On a **Team / Max / Ultra** plan, the user links a Console org to get monthly API credits. → [[Cost and Free Model Options]]

## Calls the app makes
| Purpose | When | Notes |
|---|---|---|
| Validate key | Settings | list models |
| Parse resume | On upload | send PDF directly as a document block; structured output → profile JSON |
| Build persona extension | Per new JD | writes the extension `.md`; **web search** for company research (capped searches) → [[Interviewer Personas]] |
| Plan interview | Interview start | hidden question plan |
| Interviewer turns | Every turn | **streaming**, system prompt cached (base + extension + resume) |
| Grade + report | Interview end | structured output against rubric → [[Scoring and Reports]] |

## Model choice
Default to the current top general model (`claude-opus-5-5` as of 2026-11). Let the user pick in Settings — a cheaper/faster model may be fine for live turns, where latency matters most. Model choice is the user's call; we'll show the cost difference.

## Things to get right
- **Prompt caching** on the stable system prompt — biggest cost lever for a 30-turn conversation.
- **Streaming** for interviewer turns (latency) and for long reports.
- Handle `stop_reason` (`refusal`, `max_tokens`) before reading output.
- Retry/backoff on 429/5xx; clear error if the key is invalid or out of credit.
- Never log the API key or full resume text.
