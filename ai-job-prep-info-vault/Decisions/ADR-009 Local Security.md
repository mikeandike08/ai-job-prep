# ADR-009: Local Security (no login, localhost only)

Back to [[00 - Project Home]] · Status: **Accepted** (2026-11-18)

## Threat
The app has no login and only listens on `127.0.0.1`, but **web pages in the user's own browser** can still reach it. It holds the resume, transcripts, recordings and (in Docker) the API key file.
- **DNS rebinding:** an attacker's domain re-resolves to 127.0.0.1, so their page becomes "same-origin" with our API and can read everything.
- **Cross-site WebSockets and simple POSTs:** CORS doesn't cover WebSocket handshakes or "simple" requests.
- **Sandbox exfiltration:** code in the sandbox could `import()` another site's URL.

## Decision (`backend/src/jobprep/security.py`, `LocalOnlyMiddleware`)
- **Host allow-list:** only `localhost`, `127.0.0.1` and `::1` (plus `JOBPREP_ALLOWED_HOSTS` if the user deliberately exposes the app on a LAN). Anything else gets **403 `host not allowed`**, which defeats DNS rebinding.
- **Origin check** on WebSockets (closed with code 1008) and on every request that isn't GET/HEAD/OPTIONS: the Origin must match the request's own host (same origin) or a configured dev origin (Vite on :5173). Requests with no Origin (curl, the desktop launcher) are allowed.
- **Headers on every response:** `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY`, `Cross-Origin-Opener-Policy: same-origin`, and (since browser voice) `Cross-Origin-Embedder-Policy: require-corp`. That makes the page cross-origin isolated, so ONNX Runtime can use threads. Everything the app loads is same-origin, and Pyodide, the whiteboard and voice were re-verified with no console errors.
- **CSP on pages and scripts:** `default-src 'self'`, `connect-src 'self'`, and scripts only from 'self'. That also blocks `import()` from other origins inside the sandbox workers. 'unsafe-eval'/'wasm-unsafe-eval' are needed by the sandbox, and inline styles by CodeMirror.

## Verified
- 11 tests (allowed hosts, rebinding hosts, extra host, cross-site PUT/DELETE blocked, reads allowed, same-origin and dev origins allowed, cross-site and foreign-host WebSockets refused, CSP on pages and assets).
- Production build served by the backend (like the desktop app and Docker): a coding interview over the WebSocket, CodeMirror, **Python and JS runs both 5/5**, **no CSP violations** in the console, a rebinding request got 403, and `import()` from a CDN was **blocked**.

## Not covered
- Other software running locally as the same user can still call the API (the same trust level as the user's files). Add a per-launch token if that ever matters.
- Hosted/multi-user mode needs real authentication. See the accounts research.
