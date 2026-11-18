"""Local models via Ollama: the free mode (vault: Systems/Free Mode.md, ADR-006).

Talks to Ollama's native HTTP API (default http://127.0.0.1:11434):
- POST /api/chat   streaming NDJSON; `format` takes a JSON schema for structured output
- GET  /api/tags   installed models
- POST /api/pull   download a model (streamed progress)
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

import httpx
from pydantic import BaseModel, ValidationError

from jobprep.llm.base import LLMError, ProviderUnavailableError, TruncatedError
from jobprep.llm.sentences import SentenceSplitter
from jobprep.llm.types import (
    Capabilities,
    ChatEvent,
    ChatRequest,
    Done,
    HealthStatus,
    JsonResult,
    ModelInfo,
    Sentence,
    StopReason,
    SystemPart,
    TextDelta,
    Usage,
)

DEFAULT_URL = "http://127.0.0.1:11434"
# Keep the model loaded for the length of an interview so the prompt prefix is reused.
KEEP_ALIVE = "60m"
NUM_CTX = 16384
JSON_ATTEMPTS = 2

NOT_RUNNING = "Ollama isn't running. Install it from ollama.com and open it, then try again."


class OllamaProvider:
    name = "ollama"
    capabilities = Capabilities(structured_output=True)

    def __init__(self, base_url: str = DEFAULT_URL, *, client: httpx.AsyncClient | None = None):
        self.base_url = base_url.rstrip("/")
        self._client = client or httpx.AsyncClient(timeout=httpx.Timeout(600, connect=3))

    # ---- helpers ------------------------------------------------------------------

    @staticmethod
    def _messages(req: ChatRequest) -> list[dict[str, str]]:
        msgs: list[dict[str, str]] = []
        system = "\n\n".join(p.text for p in req.system)
        if system:
            msgs.append({"role": "system", "content": system})
        msgs += [{"role": m.role, "content": m.content} for m in req.messages]
        return msgs

    def _body(self, req: ChatRequest, *, stream: bool, fmt: Any = None) -> dict[str, Any]:
        body: dict[str, Any] = {
            "model": req.model,
            "messages": self._messages(req),
            "stream": stream,
            "keep_alive": KEEP_ALIVE,
            "think": False,
            "options": {"num_ctx": NUM_CTX, "num_predict": req.max_tokens},
        }
        if fmt is not None:
            body["format"] = fmt
            body["options"]["temperature"] = 0
        return body

    @staticmethod
    def _usage(final: dict[str, Any]) -> Usage:
        return Usage(
            input_tokens=final.get("prompt_eval_count", 0) or 0,
            output_tokens=final.get("eval_count", 0) or 0,
        )

    @staticmethod
    def _stop(final: dict[str, Any]) -> StopReason:
        return "max_tokens" if final.get("done_reason") == "length" else "end_turn"

    async def _post_stream(self, path: str, body: dict[str, Any]) -> AsyncIterator[dict[str, Any]]:
        try:
            async with self._client.stream("POST", self.base_url + path, json=body) as resp:
                if resp.status_code == 404:
                    await resp.aread()
                    raise LLMError(
                        resp.text,
                        user_message=f"The model '{body.get('model')}' isn't downloaded yet. "
                        "Download it in Settings.",
                    )
                if resp.status_code >= 400:
                    await resp.aread()
                    raise LLMError(f"ollama {resp.status_code}: {resp.text[:300]}")
                async for line in resp.aiter_lines():
                    if not line.strip():
                        continue
                    data = json.loads(line)
                    if "error" in data:
                        raise LLMError(f"ollama: {data['error']}")
                    yield data
        except httpx.ConnectError as e:
            raise ProviderUnavailableError(str(e), user_message=NOT_RUNNING) from e
        except httpx.TimeoutException as e:
            raise ProviderUnavailableError(str(e), user_message="The local model timed out.") from e

    # ---- LLMProvider ------------------------------------------------------------------

    async def stream_chat(self, req: ChatRequest) -> AsyncIterator[ChatEvent]:
        splitter = SentenceSplitter()
        final: dict[str, Any] = {}
        async for data in self._post_stream("/api/chat", self._body(req, stream=True)):
            text = (data.get("message") or {}).get("content", "")
            if text:
                yield TextDelta(text)
                for s in splitter.feed(text):
                    yield Sentence(s)
            if data.get("done"):
                final = data
        for s in splitter.flush():
            yield Sentence(s)
        yield Done(self._stop(final), req.model, self._usage(final), 0.0)

    async def complete_json[T: BaseModel](self, req: ChatRequest, schema: type[T]) -> JsonResult[T]:
        json_schema = schema.model_json_schema()
        # Ollama recommends also putting the schema in the prompt to ground the output.
        hint = "\n\nRespond with JSON only, matching this JSON schema:\n" + json.dumps(
            json_schema, sort_keys=True
        )
        req = req.model_copy(update={"system": [*req.system, SystemPart(text=hint)]})
        usage = Usage()
        last_error: Exception | None = None
        for _ in range(JSON_ATTEMPTS):
            content, final = "", {}
            async for data in self._post_stream(
                "/api/chat", self._body(req, stream=True, fmt=json_schema)
            ):
                content += (data.get("message") or {}).get("content", "")
                if data.get("done"):
                    final = data
            usage = usage + self._usage(final)
            if self._stop(final) == "max_tokens":
                raise TruncatedError("local model hit num_predict")
            try:
                return JsonResult(schema.model_validate_json(content), req.model, usage, 0.0)
            except ValidationError as e:
                last_error = e
        raise LLMError(
            f"invalid JSON from local model: {last_error}",
            user_message="The local model returned malformed output. Try again or pick a "
            "larger model.",
        )

    async def list_models(self) -> list[ModelInfo]:
        try:
            resp = await self._client.get(self.base_url + "/api/tags")
            resp.raise_for_status()
        except httpx.ConnectError as e:
            raise ProviderUnavailableError(str(e), user_message=NOT_RUNNING) from e
        return [ModelInfo(m["name"], m["name"]) for m in resp.json().get("models", [])]

    async def check_ready(self) -> HealthStatus:
        try:
            models = await self.list_models()
        except LLMError as e:
            return HealthStatus(False, e.user_message)
        if not models:
            return HealthStatus(False, "Ollama is running but no models are downloaded yet.")
        return HealthStatus(True, f"Ollama is running with {len(models)} model(s).")

    async def pull(self, model: str) -> AsyncIterator[dict[str, Any]]:
        """Download a model, yielding Ollama's progress objects."""
        async for data in self._post_stream("/api/pull", {"model": model, "stream": True}):
            yield data
