# Cost and Free Model Options

Back to [[00 - Project Home]] · Related: [[ADR-002 Claude Auth Model]], [[Claude Integration]]

Researched 2026-11-17. The owner asked whether using the API costs extra on top of a Claude subscription, and whether a free model is an option.

## Does the API cost extra beyond a subscription?
**It depends on the plan.** Source: Anthropic support, *"Monthly API credits for Max, Ultra, and Team plans"* (support.claude.com/en/articles/17154008) and *"Use the Claude Agent SDK with your Claude plan"* (…/15036540).

| Plan | Monthly API credit included | Effect for our app |
|---|---|---|
| Free | none | pay-as-you-go API |
| **Pro** | **none** | pay-as-you-go API |
| **Max** | **$100 / month** | likely free in practice (see estimates below) |
| Ultra | $200 / month | free in practice |
| Team | $20 per Standard seat, $100 per Premium seat (pooled, capped at $500) | free in practice |

How the credit works:
- Claimed on claude.ai → Settings → Billing → "API credits" → **Link organization** (a Claude Console org). Plan must be active 7+ days. Only one linked org, and you need support to change it.
- **Covers the Messages API**, the Agent SDK, Managed Agents, and `claude -p` *when run with an API key from the linked org*. That is exactly how our app calls Claude.
- **Does not roll over.** When it runs out, requests stop until next month unless you buy credits or turn on auto-reload. Usage is never charged to the subscription.
- Doesn't cover "third-party app usage billed through linked billing" or Bedrock/Vertex/Foundry. Our app uses the user's own key directly, so it isn't affected.
- New Console accounts may get a small one-time trial credit. Third-party sources say about $5; I didn't verify this.

**Signing in with the subscription itself (OAuth)** for the Agent SDK or `claude -p` draws from normal subscription limits. Anthropic's terms have gone back and forth during 2026 on whether third-party apps may do this. **Don't build on it.** An API key from a linked org is the supported path.

## Owner's situation (2026-11-17)
The owner's Team plan is **provided to them** (they don't own or administer it), so they **can't get an API key or credits from it**. Using an employer-provided subscription for a personal project isn't an option either. That leaves:

| Option | Cost | Quality | Notes |
|---|---|---|---|
| **Personal Console account** (platform.claude.com, own card, prepaid credits) | Haiku 5.5 ≈ 2¢, Sonnet 5.5 ≈ 25¢, Opus 5.5 ≈ 50¢ per interview (estimates) | Best | A small prepaid amount goes a long way. Set a workspace spend limit. New accounts may get a small trial credit (unverified) |
| **Local model via Ollama** | $0 | Weaker | Needs a decent machine → [[Free Mode]] |
| **Hybrid**: local interviewer plus personal key for persona + grading | a few cents per interview | Good where it matters | Probably the best fit |
| Sign in with the provided subscription (Claude Code / `claude -p`) | — | — | ❌ The subscription belongs to someone else, and third-party app use is restricted |
| Free cloud tiers | $0 | Varies | ❌ Training-on-resume concerns |

**Implication for the product:** many target users (students, job seekers) won't have API access either, so **free mode is more important than first assumed**. Proposal: build `OllamaProvider` early so development and testing cost $0.

## Linking a Console org on a Team plan (for users who own a plan)
A **Console org** is your account on the Claude Platform (platform.claude.com). That's where API keys are created and API usage is billed. It is separate from the claude.ai workspace where you chat. "Linking" tells Anthropic to deposit your Team plan's monthly API credit into that Console org.

Steps:
1. A **Team Owner or Primary Owner** opens claude.ai → **Organization settings → Billing → API credits → Link organization**.
2. They choose an existing Console org or create one, accept the Supplemental Credit Terms, and confirm. They need the Owner, Admin, or Billing role in that Console org, and the Team plan must have been active for 7 days or more.
3. In the Console org, create an API key for this app and paste it into our Settings page.
4. Usage is then drawn from the monthly credit first. The pool is $20 per Standard seat and $100 per Premium seat, capped at $500/month, and it's **shared by everyone with a key in that org**. When it runs out, calls stop unless purchased credits or auto-reload exist. Your Team subscription is never charged.

Caveats:
- Only **one** Console org can be linked, and changing it requires contacting support. Pick carefully, because the same org may already be used for other work.
- The credit is a **pooled team budget**. If the Team plan belongs to an employer, check with them before using it for a personal project.
- In the Console you can create a separate **workspace** with a spend limit for this app, so it can't use up the team's pool.

## What one interview would cost (rough estimate, to be measured)
Assumptions: about 30 turns, about 6k-token cached system prompt (base + extension + resume), conversation grows to about 15k tokens, about 450 output tokens per turn including thinking, one report call, and one persona build.

| Model | Price (input / output per 1M tokens) | ≈ cost per interview | Interviews per $100 Max credit |
|---|---|---|---|
| Opus 5.5 | $4 / $20 (cache read $0.20) | ~$0.50 | ~200 |
| Sonnet 5.5 | $2 / $10 (cache read $0.10) | ~$0.25 | ~400 |
| Haiku 5.5 | $0.10 / $0.50 | ~$0.02 | thousands |

These assume prompt caching is on, and without it costs are several times higher. Real numbers come from the M1 prototype. The app should show the cost of each interview.

## Truly free options
| Option | Cost | Quality as an interviewer | Privacy | Notes |
|---|---|---|---|---|
| **Claude Haiku 5.5** | ~2¢ per interview | Decent; weaker follow-ups and grading | Anthropic API | Not free, but close. A $5 top-up covers a lot of practice |
| **Local model via Ollama** (Qwen, Llama, Gemma, gpt-oss…) | $0 | Noticeably weaker; grading consistency is a concern | Fully local | Needs a strong machine (16–32 GB+ RAM / GPU), and it competes with Kokoro and Whisper for the same hardware |
| **Free API tiers** (Gemini, Groq, Cerebras, OpenRouter `:free`) | $0 up to daily caps | Varies | ⚠️ some free tiers may use prompts for training, which is a problem for **resumes** | Caps change often; adds a second provider |

## Recommendation (proposed)
1. **Keep Claude as the only provider for v1.** That was the owner's choice, and it gives the best interviewer and grader.
2. Per-task model picker in Settings: the live interviewer can use a cheaper model, while persona building and grading use the strongest model the user can afford. **Max/Ultra/Team users** get this effectively free through their monthly credit. **Pro/free users** pay roughly cents per interview.
3. Put the LLM behind a small **provider interface** now (cheap to do), so a **local Ollama "free mode"** can be added later without a rewrite. → [[Open Questions]]
4. Don't use free cloud tiers that may train on resumes.
