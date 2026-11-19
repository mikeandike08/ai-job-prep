"""Local-only protections for an app with no login (vault: Decisions/ADR-009 Local Security.md).

The backend only listens on 127.0.0.1, but a web page in the user's browser can still try to
reach it:
- **DNS rebinding:** an attacker's domain is re-pointed at 127.0.0.1 so the browser treats our
  API as same-origin with their page. Blocked by accepting only requests whose `Host` is a
  loopback name (or one the user explicitly allows).
- **Cross-site WebSockets / form posts:** browsers don't apply CORS to WebSocket handshakes or
  simple POSTs. Blocked by rejecting a foreign `Origin` on WebSockets and on any request that
  isn't GET/HEAD/OPTIONS.
Every HTTP response also gets defensive headers, and pages/scripts get a Content-Security-Policy
that only allows our own origin (which also stops sandbox code from `import()`-ing other sites).
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Iterable
from typing import Any
from urllib.parse import urlsplit

Scope = dict[str, Any]
Receive = Callable[[], Awaitable[dict[str, Any]]]
Send = Callable[[dict[str, Any]], Awaitable[None]]
ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]

LOOPBACK_HOSTS = ("localhost", "127.0.0.1", "::1")
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

# 'unsafe-eval' / 'wasm-unsafe-eval': the code sandbox (Pyodide, JS `new Function`) needs them.
# 'unsafe-inline' styles: CodeMirror injects style elements.
CSP = "; ".join(
    [
        "default-src 'self'",
        "script-src 'self' 'wasm-unsafe-eval' 'unsafe-eval'",
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data: blob:",
        "font-src 'self' data:",
        "media-src 'self' blob:",
        "connect-src 'self'",
        "worker-src 'self' blob:",
        "object-src 'none'",
        "base-uri 'none'",
        "frame-ancestors 'none'",
        "form-action 'self'",
    ]
)
BASE_HEADERS = [
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"no-referrer"),
    (b"x-frame-options", b"DENY"),
    (b"cross-origin-opener-policy", b"same-origin"),
    # With COOP above, this makes the page cross-origin isolated, which lets the browser
    # voice (ONNX Runtime) use several threads. Everything the app loads is same-origin.
    (b"cross-origin-embedder-policy", b"require-corp"),
]


def _hostname(host_header: str) -> str:
    """'localhost:8000' -> 'localhost', '[::1]:8000' -> '::1'."""
    return (urlsplit("//" + host_header).hostname or "").lower()


class LocalOnlyMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        *,
        extra_hosts: Iterable[str] = (),
        extra_origins: Iterable[str] = (),
        hsts: bool = False,
    ) -> None:
        self.app = app
        self.base_headers = list(BASE_HEADERS)
        if hsts:  # hosted over HTTPS
            self.base_headers.append(
                (b"strict-transport-security", b"max-age=31536000; includeSubDomains")
            )
        self.hosts = {*LOOPBACK_HOSTS, *(h.lower() for h in extra_hosts)}
        self.origins = {o.rstrip("/").lower() for o in extra_origins}

    def _headers(self, scope: Scope) -> dict[str, str]:
        return {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}

    def _origin_ok(self, origin: str, host: str, scheme: str) -> bool:
        origin = origin.rstrip("/").lower()
        if origin in self.origins:
            return True
        parts = urlsplit(origin)
        # Same origin as the request itself (e.g. the page this backend served).
        return parts.netloc == host.lower() and parts.scheme in (
            scheme,
            scheme.replace("ws", "http"),
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        headers = self._headers(scope)
        host = headers.get("host", "")
        if _hostname(host) not in self.hosts:
            await self._reject(scope, receive, send, "host not allowed")
            return
        origin = headers.get("origin")
        needs_origin_check = scope["type"] == "websocket" or scope["method"] not in SAFE_METHODS
        scheme = "http" if scope["type"] == "http" else "ws"
        if origin and needs_origin_check and not self._origin_ok(origin, host, scheme):
            await self._reject(scope, receive, send, "cross-origin request blocked")
            return
        if scope["type"] == "websocket":
            await self.app(scope, receive, send)
            return
        is_api = scope["path"].startswith("/api/")

        async def send_with_headers(message: dict[str, Any]) -> None:
            if message["type"] == "http.response.start":
                extra = list(self.base_headers)
                if not is_api:
                    extra.append((b"content-security-policy", CSP.encode()))
                message = {**message, "headers": [*message.get("headers", []), *extra]}
            await send(message)

        await self.app(scope, receive, send_with_headers)

    async def _reject(self, scope: Scope, receive: Receive, send: Send, reason: str) -> None:
        if scope["type"] == "websocket":
            await receive()  # websocket.connect
            await send({"type": "websocket.close", "code": 1008, "reason": reason})
            return
        body = f'{{"detail": "{reason}"}}'.encode()
        await send(
            {
                "type": "http.response.start",
                "status": 403,
                "headers": [(b"content-type", b"application/json"), *BASE_HEADERS],
            }
        )
        await send({"type": "http.response.body", "body": body})
