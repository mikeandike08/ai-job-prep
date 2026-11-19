# ADR-011: Hosted mode (accounts, bring your own key)

Back to [[00 - Project Home]] · Status: **Accepted** (2026-11-18) · Research: [[Accounts and Hosting]]

## Decision
The owner chose option **B: hosted, users bring their own key**.
- **One codebase, two modes:** `JOBPREP_MODE=local` (the default: desktop app and your own Docker) or `hosted`.
- **Local mode is unchanged:** one implicit user, no sign-in, localhost only.

## Accounts (hosted)
- **Email + password, built in.** No third-party account is needed to self-host. Passwords use Argon2id (`argon2-cffi`) and are rehashed on login when parameters change.
  - An external provider (Clerk/WorkOS/Supabase) can replace this later behind the same `get_user` dependency.
- **Sessions:**
  - a 256-bit random token in an `HttpOnly`, `SameSite=Lax`, `Secure` cookie;
  - only its SHA-256 is stored (`auth_sessions`);
  - 30 days, then sign in again;
  - sign-out deletes the row.
- **CSRF:** a `SameSite=Lax` cookie plus the existing Origin check on writes and WebSockets ([[ADR-009 Local Security]]).
- **Brute force:** 10 login attempts per IP+email per 15 minutes, and 5 sign-ups per IP per hour (in memory). The "wrong email or password" message is the same for unknown emails, and the timing is equalised with a dummy hash.
- **Sign-ups** can be closed with `JOBPREP_SIGNUP_OPEN=false`.
- **Delete account** (password required) removes the user and cascades to everything, including files and the stored key.

## Users' API keys
- Stored per user in `user_secrets`, encrypted with Fernet. The key is derived via HKDF from `JOBPREP_SECRET_KEY`, which the server refuses to start without (32+ characters).
- Only a masked form is ever returned. Changing the server secret makes stored keys unreadable, and users then paste them again.
- Each request gets a provider factory reading that user's key (`ProviderFactory.with_secrets`).

## Tenant isolation fixes (found while building this)
These were fine with one local user but wrong with several:
- **Usage rows** had no `user_id`, so Costs and budgets summed everyone. Migration 0009 adds the column and backfills existing rows to the local user.
- **Export** zipped the whole database. Hosted export is now this user's rows as JSON plus their own files.
- **"Delete all"** deleted every user's usage and wiped the shared resume and persona folders. It's now scoped to the user.
- **The interview WebSocket** never checked ownership. It now authenticates by cookie and returns "not found" for other users' interviews (in both modes).
- **Interviewer-note `.md` files** aren't written when hosted (the database copy is the source).

## Off when hosted (for now)
- **Server-side voice** (Kokoro/Whisper install, speak, transcribe) returns 404. Voice runs **in the browser** instead (see [[Voice Pipeline]] § Browser engine), so the server only proxies and caches ~190 MB of model files once (they live on the data volume).
- **Local models / Free and Hybrid modes:** the server's Ollama would be shared by everyone and is reachable only from the server. Choosing a non-Claude model returns 422.

## Deploying
- **What runs:** the same Docker image. `fly.toml` (repo root) runs one machine with a 1 GB volume for SQLite and files, HTTPS forced and auto-stop off (WebSockets).
- **Required settings:**
  - `JOBPREP_SECRET_KEY` (a Fly secret);
  - `JOBPREP_ALLOWED_HOSTS` set to the public host;
  - `JOBPREP_CORS_ORIGINS=[]`.
  The app refuses to start hosted without a secret key or allowed hosts.
- **Behind a proxy:** uvicorn trusts `X-Forwarded-For` in hosted mode, for rate limits. The app port must only be reachable through the platform proxy.
- **HSTS** is sent when hosted with secure cookies.
- **Single machine** until Postgres and a shared rate limiter land. Budget about $10–15/mo on Fly (1 GB shared CPU plus a volume).

## Verified (2026-11-18)
- **11 backend tests:**
  - misconfiguration refused;
  - every API needs sign-in;
  - sign-up, login and logout with HttpOnly/SameSite cookies;
  - rate limit; closed sign-ups;
  - keys per user and encrypted;
  - **user B can't see or touch user A's interviews, jobs, resume, usage or WebSocket**, and B's export and "delete all" only cover B;
  - server features off; delete account; HSTS and Secure cookie;
  - local mode unchanged.
  164 backend tests in total.
- **2 frontend tests** (sign-in gate, 401 returns to sign-in). 25 in total.
- **In the browser** against the production build in hosted demo mode:
  - signed up; the session survived a reload; the cookie is hidden from page scripts;
  - hosted wording on Home and Settings; AI mode and Voice hidden;
  - the interview WebSocket authenticated by cookie;
  - signing out returns to sign-in and the API answers 401.
- **Not yet deployed:** this needs the owner's Fly (or other) account.

## Next
1. ~~Browser voice~~ (done: see [[Voice Pipeline]] § Browser engine).
2. Postgres (`JOBPREP_DATABASE_URL`) and S3/R2 file storage to run more than one machine.
3. Email verification and password reset (needs an email provider).
4. Host the desktop update feed on the same domain ([[ADR-010 Auto-updates]]).
