# Accounts and Hosting (research, 2026-11-18)

Back to [[00 - Project Home]] · Status: **Decided: option B** → [[ADR-011 Hosted Mode]] · Related: [[ADR-009 Local Security]], [[ADR-010 Auto-updates]], [[Cost and Free Model Options]], [[Data Model]]

## Where we are
- **A local-first app.** It ships as a desktop app (Tauri) or with Docker, has one implicit user, uses SQLite, and has no login. The localhost-only checks in [[ADR-009 Local Security]] stand in for authentication.
- **Already multi-tenant shaped.** Every table has `user_id`, and every API route gets the user from one dependency (`deps.get_user`, currently "the first user row"). Swapping that for a real session is a small change.
- **Not multi-tenant yet:**
  - **API key:** one global slot (OS keychain or a Docker secret file). It would need to be per user and encrypted.
  - **Files:** resumes, recordings and personas live in local folders. They'd need per-user object storage.
  - **Voice:** Kokoro and Whisper run as local processes. On a server they need CPU/GPU capacity per concurrent user, which is the expensive part.
  - **Security:** the localhost guard is the only protection. It would be replaced by sessions, CSRF protection and rate limits.
- **Already client-side:** the code sandbox (Pyodide/JS workers) runs in the browser, which is good for hosting because there's no server-side code execution.

## The three realistic shapes

### A. Stay local, add optional sign-in for sync (smallest)
- **What:** the desktop app stays as it is. An optional account syncs history, reports and progress across devices.
- **Server:** a small sync API plus Postgres. No LLM or voice on the server: the API key stays on each device (BYOK).
- **Pros:** cheap (one small machine), privacy story intact, no billing.
- **Cons:** sync conflicts and an encryption decision (end-to-end, or trust the server). Little value for one person on one laptop.

### B. Hosted web app, bring your own key (middle)
- **What:** a hosted site at a domain with accounts. Users paste their own Anthropic key (or use Free mode with their own Ollama). It's the same app, multi-tenant.
- **Voice:** move TTS and STT into the browser so the server never runs them.
  - **TTS:** Kokoro runs in-browser via `kokoro-js` (Transformers.js, WebGPU with a WASM fallback). It's the same model and voices we already use, about 1–2× realtime on WebGPU.
  - **STT:** Whisper `tiny`/`base` runs in-browser through Transformers.js. `small` is about 1× realtime on WebGPU, so it's borderline. Safari's WebGPU support is still patchy.
  - Server cost then becomes basically the web app plus the DB.
- **Keys:** encrypted per user (envelope encryption with a KMS key), never logged, and used only server-side for that user's requests. The alternative is to keep keys in the browser and proxy each call, which is simpler to trust but awkward because research and grading run server-side.
- **Infra:** one app container (FastAPI + static frontend, WebSockets), managed Postgres, and S3-compatible storage (R2/S3) for resumes and recordings.
  - On Fly.io, the smallest shared machine is about $2.19/mo, with RAM at $6/GB/mo from 2026-10-01. WebSocket apps don't idle down, so budget about 1 GB always-on (≈ $8–15/mo) plus Postgres.
  - Railway or Render are similar. A Hetzner VPS is cheaper but more ops.
- **Auth:** buy, don't build.
  - Clerk's free tier is now 50k *monthly retained users* (changed 2026-02-05; Pro is $25/mo).
  - Alternatives: Supabase Auth (pairs with its Postgres), WorkOS AuthKit, Auth0.
  - Self-hosted alternatives: fastapi-users or passkeys plus magic links, which is more work and more risk.
- **Pros:** anyone can use it from a link; the desktop app could even point at it. Costs scale gently because users pay for their own LLM.
- **Cons:**
  - We'd hold resumes and interview recordings, which is PII. That needs a privacy policy, deletion, and backups.
  - Abuse handling: sign-up spam, plus web search going through users' keys.
  - BYOK is friction for non-developers.

### C. Hosted with a platform key and billing (largest)
- **What:** as B, but we pay Anthropic and charge users through Stripe subscriptions or credits.
- **Cost:** an interview costs about $0.02–$0.50 depending on model and length (see [[Cost and Free Model Options]]). The current Opus default is the high end, so tiered plans would route the live interviewer to Sonnet/Haiku.
- **Needs:**
  - metering (we already record per-call usage and cost);
  - per-user budgets (already built for BYOK);
  - abuse limits;
  - Stripe;
  - terms of service;
  - tax.
- **Pros:** the easiest product for end users. **Cons:** it's a business, with real financial risk if usage spikes.

## Recommendation
- **Go to B first, built so that C is an add-on later.** Concretely, in this order:
  1. **Accounts in the existing backend.** Add a pluggable auth dependency, keeping "local mode" (no login) as the default for desktop and Docker. Hosted mode uses an auth provider's JWT/session.
  2. **Per-user encrypted API keys.**
  3. **Storage abstraction** (local folder or S3).
  4. **Postgres support.** Alembic already exists; SQLite stays for local.
  5. **Browser voice:** kokoro-js plus browser Whisper behind the existing voice interface, with the server engines kept for desktop.
  6. **Deploy:** one container on Fly or Railway, managed Postgres and R2. Staging first.
- **Why B before C:** B tests whether people want it without us carrying LLM cost. C is mostly billing on top of B.
- **Desktop and Docker stay** fully local and private. Hosted is an additional way to use the app, not a replacement.

## Side effect worth noting
Hosting the update feed on the same domain (or R2) would also unblock auto-updates, which are blocked by the private repo ([[ADR-010 Auto-updates]]).

## Questions for the owner
1. **Who is it for?** Just you on several devices (→ A), friends/classmates with their own keys (→ B), or the public as a product (→ C)?
2. **Will you pay for hosting** (~$15–40/mo for B), and is there a budget for LLM costs if we ever do C?
3. **Auth provider:** OK with a third party (Clerk/Supabase/WorkOS), or self-hosted only?
4. **Data you're comfortable holding:** resumes and recordings of other people's voices mean PII. Should hosted mode keep recordings off (transcripts only)?
5. **Domain and name:** is there a domain? Is it public or invite-only at first?
6. **Repo visibility:** making the repo, or just its releases, public would also fix auto-updates. Is that OK?

## Sources
- [kokoro-js (npm)](https://npmjs.com/package/kokoro-js), [Browser TTS showdown 2026](https://offlinetts.com/blog/browser-tts-showdown-kokoro-piper-kitten/), [TTS benchmarks](https://voicechanger.live/text-to-speech/benchmarks)
- [Browser speech recognition in 2026](https://offlinetts.com/blog/browser-speech-recognition-whisper-comparison/), [Transformers.js WebGPU tutorial](https://noqta.tn/en/tutorials/transformers-js-webgpu-browser-ai-nextjs-2026)
- [Clerk pricing explained](https://clerk.com/articles/clerk-pricing-explained), [apicostcalc: Clerk](https://apicostcalc.com/clerk.html)
- [Fly.io 2026 pricing update](https://fly.io/pricing-update/), [Fly.io resource pricing](https://fly.io/docs/pricing/), [Railway vs Fly.io](https://findstack.com/resources/railway-vs-fly-io)
