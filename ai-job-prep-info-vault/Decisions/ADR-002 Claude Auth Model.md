# ADR-002: Claude Auth — Bring Your Own API Key

Back to [[00 - Project Home]] · Status: **Accepted** (2026-11-17)

## Context
Owner's request: "User will have to connect an API Key/MCP to Claude … they must have their own Claude subscription."

## Push-back ⚠️
1. **A Claude subscription (Pro/Max) and an API key are different things.** Subscriptions cover claude.ai / Claude Code. API usage is billed separately, pay-as-you-go, via the Claude Console (platform.claude.com). A third-party app should not sign users in with their claude.ai subscription — Anthropic doesn't allow third-party products to offer claude.ai login. So the user needs an **API key**, not just a subscription.
2. **MCP isn't how an app connects to Claude.** MCP lets *Claude* call *tools*. Our app calls Claude directly through the **Messages API** with the official SDK. Generating interviewer `.md` files is just an API call whose output we save. (If we later want Claude Desktop / Claude Code to use our app's data, *we* could expose an MCP server — that's a separate, optional feature.)

## Decision (proposed)
- User pastes an **Anthropic API key** in Settings; we validate it with a cheap call (e.g. list models).
- Store it in the **OS keychain** (macOS Keychain / Windows Credential Manager / libsecret), never in Postgres in plain text, never in logs.
- All Claude calls go through one backend module: [[Claude Integration]].

## Cost to the user
- **Max / Ultra / Team** plans include a monthly API credit ($100 / $200 / per-seat). Linking a Console org to the plan makes our app effectively free for them.
- **Pro / free** users pay as they go, roughly $0.02–$0.50 per interview depending on the model.
- Full breakdown and free-model options: [[Cost and Free Model Options]].
- Owner accepted this approach on 2026-11-17 and asked for free alternatives to be researched.

Related: [[Open Questions]]
