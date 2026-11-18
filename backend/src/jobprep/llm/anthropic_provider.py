"""Claude via the official Anthropic Python SDK (vault: Systems/Claude Integration.md).

Only this module imports `anthropic`. Notes:
- Streams via the beta Messages API so we can opt into server-side refusal fallbacks
  (`fallbacks="default"`), which re-runs a declined request on a fallback model.
- The last cacheable system part gets a cache breakpoint, and top-level automatic
  caching covers the growing conversation, so long interviews stay cheap.
- `pause_turn` (server tools like web search pausing a long turn) is resumed
  transparently by re-sending the assistant content.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import anthropic
from pydantic import BaseModel

from jobprep.llm.base import (
    AuthError,
    InsufficientCreditError,
    LLMError,
    ProviderUnavailableError,
    RateLimitError,
    RefusalError,
    TruncatedError,
)
from jobprep.llm.pricing import estimate_cost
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
    TextDelta,
    Usage,
)

FALLBACK_BETA = "server-side-fallback-2026-07-01"
WEB_SEARCH_TOOL = "web_search_20260209"
MAX_PAUSE_RESUMES = 5
_KNOWN_STOPS: set[str] = {"end_turn", "max_tokens", "stop_sequence", "refusal", "pause_turn"}


class AnthropicProvider:
    name = "anthropic"
    capabilities = Capabilities(
        web_search=True,
        pdf_input=True,
        prompt_caching=True,
        structured_output=True,
        reports_cost=True,
    )

    def __init__(self, api_key: str, *, client: anthropic.AsyncAnthropic | None = None) -> None:
        self._client = client or anthropic.AsyncAnthropic(api_key=api_key, max_retries=3)

    # ---- request building -------------------------------------------------

    @staticmethod
    def _system(req: ChatRequest) -> list[dict[str, Any]]:
        blocks: list[dict[str, Any]] = [{"type": "text", "text": p.text} for p in req.system]
        cache_idx = [i for i, p in enumerate(req.system) if p.cache]
        if cache_idx:
            blocks[cache_idx[-1]]["cache_control"] = {"type": "ephemeral"}
        return blocks

    def _params(self, req: ChatRequest, messages: list[dict[str, Any]]) -> dict[str, Any]:
        params: dict[str, Any] = {
            "model": req.model,
            "max_tokens": req.max_tokens,
            "messages": messages,
            "betas": [FALLBACK_BETA],
            "fallbacks": "default",
        }
        if req.system:
            params["system"] = self._system(req)
        if req.effort:
            params["output_config"] = {"effort": req.effort}
        if req.web_search_max_uses:
            params["tools"] = [
                {"type": WEB_SEARCH_TOOL, "name": "web_search", "max_uses": req.web_search_max_uses}
            ]
        return params

    @staticmethod
    def _messages(req: ChatRequest) -> list[dict[str, Any]]:
        return [{"role": m.role, "content": m.content} for m in req.messages]

    @staticmethod
    def _usage(msg: Any) -> Usage:
        u = msg.usage
        stu = getattr(u, "server_tool_use", None)
        return Usage(
            input_tokens=u.input_tokens or 0,
            output_tokens=u.output_tokens or 0,
            cache_read_tokens=getattr(u, "cache_read_input_tokens", 0) or 0,
            cache_write_tokens=getattr(u, "cache_creation_input_tokens", 0) or 0,
            web_searches=(getattr(stu, "web_search_requests", 0) or 0) if stu else 0,
        )

    @staticmethod
    def _stop(msg: Any) -> StopReason:
        reason = msg.stop_reason or "other"
        return reason if reason in _KNOWN_STOPS else "other"  # type: ignore[return-value]

    # ---- LLMProvider ------------------------------------------------------

    async def stream_chat(self, req: ChatRequest) -> AsyncIterator[ChatEvent]:
        messages = self._messages(req)
        splitter = SentenceSplitter()
        total = Usage()
        model = req.model
        stop: StopReason = "other"
        try:
            for _ in range(MAX_PAUSE_RESUMES + 1):
                params = self._params(req, messages)
                params["cache_control"] = {"type": "ephemeral"}
                async with self._client.beta.messages.stream(**params) as stream:
                    async for event in stream:
                        if event.type == "text":
                            yield TextDelta(event.text)
                            for s in splitter.feed(event.text):
                                yield Sentence(s)
                    final = await stream.get_final_message()
                total = total + self._usage(final)
                model = final.model or model
                stop = self._stop(final)
                if stop != "pause_turn":
                    break
                messages = [*messages, {"role": "assistant", "content": final.content}]
        except anthropic.APIError as e:
            raise _map_error(e) from e

        for s in splitter.flush():
            yield Sentence(s)
        yield Done(stop, model, total, estimate_cost(model, total))

    async def complete_json[T: BaseModel](self, req: ChatRequest, schema: type[T]) -> JsonResult[T]:
        params = self._params(req, self._messages(req))
        try:
            resp = await self._client.beta.messages.parse(output_format=schema, **params)
        except anthropic.APIError as e:
            raise _map_error(e) from e
        stop = self._stop(resp)
        if stop == "refusal":
            raise RefusalError(f"refusal: {getattr(resp, 'stop_details', None)}")
        if stop == "max_tokens":
            raise TruncatedError("structured output hit max_tokens")
        parsed = resp.parsed_output
        if parsed is None:
            raise LLMError("model returned no structured output")
        usage = self._usage(resp)
        model = resp.model or req.model
        return JsonResult(parsed, model, usage, estimate_cost(model, usage))

    async def list_models(self) -> list[ModelInfo]:
        try:
            page = await self._client.models.list(limit=100)
        except anthropic.APIError as e:
            raise _map_error(e) from e
        return [ModelInfo(m.id, getattr(m, "display_name", m.id)) for m in page.data]

    async def check_ready(self) -> HealthStatus:
        try:
            await self._client.models.list(limit=1)
        except anthropic.APIError as e:
            err = _map_error(e)
            return HealthStatus(False, err.user_message)
        return HealthStatus(True, "API key is valid.")


def _map_error(e: anthropic.APIError) -> LLMError:
    detail = f"{type(e).__name__}: {getattr(e, 'message', str(e))}"
    if isinstance(e, anthropic.AuthenticationError | anthropic.PermissionDeniedError):
        return AuthError(detail)
    if isinstance(e, anthropic.RateLimitError):
        return RateLimitError(detail)
    if isinstance(e, anthropic.APIConnectionError):  # includes timeouts
        return ProviderUnavailableError(detail)
    if isinstance(e, anthropic.BadRequestError) and "credit balance" in detail.lower():
        return InsufficientCreditError(detail)
    if isinstance(e, anthropic.APIStatusError) and e.status_code >= 500:
        return ProviderUnavailableError(detail)
    return LLMError(detail)
