"""Provider tests. The Anthropic client is mocked: no network, no cost."""

from __future__ import annotations

from types import SimpleNamespace as NS
from typing import Any

import anthropic
import httpx2
import pytest
from pydantic import BaseModel

from jobprep.llm import (
    AuthError,
    ChatMessage,
    ChatRequest,
    Done,
    InsufficientCreditError,
    NotConfiguredError,
    ProviderFactory,
    RefusalError,
    Sentence,
    SystemPart,
    TextDelta,
)
from jobprep.llm.anthropic_provider import AnthropicProvider
from jobprep.llm.base import LLMProvider
from jobprep.llm.fake_provider import FakeProvider
from jobprep.secrets import ANTHROPIC_KEY, MemoryStore

# ---- a tiny fake of the parts of AsyncAnthropic we use -----------------------


def _msg(content: list[Any], stop: str = "end_turn", **usage: int) -> NS:
    u = NS(
        input_tokens=usage.get("input", 10),
        output_tokens=usage.get("output", 5),
        cache_read_input_tokens=usage.get("cache_read", 0),
        cache_creation_input_tokens=usage.get("cache_write", 0),
        server_tool_use=NS(web_search_requests=usage.get("searches", 0)),
    )
    return NS(content=content, stop_reason=stop, usage=u, model="claude-opus-5-5")


class _Stream:
    def __init__(self, texts: list[str], final: NS) -> None:
        self._texts, self._final = texts, final

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    def __aiter__(self):
        async def gen():
            for t in self._texts:
                yield NS(type="text", text=t)

        return gen()

    async def get_final_message(self):
        return self._final


class _BetaMessages:
    def __init__(self, streams: list[_Stream] | None = None, parsed: Any = None, error=None):
        self.streams = streams or []
        self.parsed = parsed
        self.error = error
        self.calls: list[dict[str, Any]] = []

    def stream(self, **params):
        self.calls.append(params)
        if self.error:
            raise self.error
        return self.streams.pop(0)

    async def parse(self, **params):
        self.calls.append(params)
        if self.error:
            raise self.error
        return self.parsed


def _client(beta: _BetaMessages) -> Any:
    async def models_list(limit: int = 20):
        if beta.error:
            raise beta.error
        return NS(data=[NS(id="claude-opus-5-5", display_name="Claude Opus 5.5")])

    return NS(beta=NS(messages=beta), models=NS(list=models_list))


def _status_error(cls, status: int, msg: str):
    req = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    resp = httpx2.Response(status, request=req)
    return cls(msg, response=resp, body={"error": {"message": msg}})


REQ = ChatRequest(
    model="claude-opus-5-5",
    system=[SystemPart(text="base", cache=True), SystemPart(text="resume", cache=True),
            SystemPart(text="session")],
    messages=[ChatMessage(role="user", content="Hi")],
    effort="low",
)  # fmt: skip


async def _collect(provider, req=REQ):
    return [e async for e in provider.stream_chat(req)]


# ---- AnthropicProvider ---------------------------------------------------------


async def test_stream_builds_params_and_events():
    beta = _BetaMessages([_Stream(["Hello there. ", "Tell me about", " yourself."],
                                  _msg([], cache_read=100, cache_write=50))])  # fmt: skip
    p = AnthropicProvider("k", client=_client(beta))
    events = await _collect(p)

    params = beta.calls[0]
    assert params["model"] == "claude-opus-5-5"
    assert params["fallbacks"] == "default"
    assert params["betas"] == ["server-side-fallback-2026-07-01"]
    assert params["output_config"] == {"effort": "low"}
    assert params["cache_control"] == {"type": "ephemeral"}
    # cache breakpoint only on the LAST cacheable system part
    assert "cache_control" not in params["system"][0]
    assert params["system"][1]["cache_control"] == {"type": "ephemeral"}
    assert "cache_control" not in params["system"][2]
    assert "tools" not in params

    text = "".join(e.text for e in events if isinstance(e, TextDelta))
    assert text == "Hello there. Tell me about yourself."
    assert [e.text for e in events if isinstance(e, Sentence)] == [
        "Hello there.",
        "Tell me about yourself.",
    ]
    done = events[-1]
    assert isinstance(done, Done)
    assert done.stop_reason == "end_turn"
    assert done.usage.cache_read_tokens == 100
    assert done.cost_usd > 0


async def test_web_search_and_pause_turn_resume():
    paused = _msg([NS(type="server_tool_use")], stop="pause_turn", searches=2)
    beta = _BetaMessages([_Stream(["Researching. "], paused),
                          _Stream(["Done."], _msg([], searches=1))])  # fmt: skip
    p = AnthropicProvider("k", client=_client(beta))
    req = REQ.model_copy(update={"web_search_max_uses": 5})
    events = await _collect(p, req)

    assert beta.calls[0]["tools"][0]["type"] == "web_search_20260209"
    assert beta.calls[0]["tools"][0]["max_uses"] == 5
    # second call re-sends the paused assistant content
    assert beta.calls[1]["messages"][-1]["role"] == "assistant"
    done = events[-1]
    assert done.stop_reason == "end_turn"
    assert done.usage.web_searches == 3


class Profile(BaseModel):
    name: str
    skills: list[str]


async def test_complete_json_ok_and_refusal():
    ok = _msg([], output=20)
    ok.parsed_output = Profile(name="Ada", skills=["Python"])
    beta = _BetaMessages(parsed=ok)
    p = AnthropicProvider("k", client=_client(beta))
    res = await p.complete_json(REQ, Profile)
    assert res.value.name == "Ada"
    assert beta.calls[0]["output_format"] is Profile

    refused = _msg([], stop="refusal")
    refused.parsed_output = None
    refused.stop_details = NS(category="other", explanation="no")
    p2 = AnthropicProvider("k", client=_client(_BetaMessages(parsed=refused)))
    with pytest.raises(RefusalError):
        await p2.complete_json(REQ, Profile)


async def test_error_mapping():
    auth = _status_error(anthropic.AuthenticationError, 401, "invalid x-api-key")
    p = AnthropicProvider("k", client=_client(_BetaMessages(error=auth)))
    with pytest.raises(AuthError):
        await _collect(p)
    status = await p.check_ready()
    assert not status.ok and "rejected" in status.detail

    credit = _status_error(
        anthropic.BadRequestError, 400, "Your credit balance is too low to access the API"
    )
    p = AnthropicProvider("k", client=_client(_BetaMessages(error=credit)))
    with pytest.raises(InsufficientCreditError):
        await p.complete_json(REQ, Profile)


async def test_check_ready_ok():
    p = AnthropicProvider("k", client=_client(_BetaMessages()))
    assert (await p.check_ready()).ok
    assert (await p.list_models())[0].id == "claude-opus-5-5"


# ---- FakeProvider + factory ---------------------------------------------------


async def test_fake_provider_conforms_and_streams():
    fake = FakeProvider(replies=["One. Two."], json_replies=[{"name": "A", "skills": []}])
    assert isinstance(fake, LLMProvider)
    assert isinstance(AnthropicProvider("k", client=_client(_BetaMessages())), LLMProvider)
    events = await _collect(fake)
    assert [e.text for e in events if isinstance(e, Sentence)] == ["One.", "Two."]
    assert (await fake.complete_json(REQ, Profile)).value.name == "A"
    assert len(fake.requests) == 2


def test_factory_requires_key_and_supports_overrides():
    secrets = MemoryStore()
    f = ProviderFactory(secrets)
    with pytest.raises(NotConfiguredError):
        f.get("anthropic")
    secrets.set(ANTHROPIC_KEY, "sk-ant-x")
    assert f.get("anthropic").name == "anthropic"

    fake = FakeProvider()
    f.register("anthropic", fake)
    provider, tm = f.for_task("interviewer_turn", None)
    assert provider is fake and tm.effort == "low"


async def test_demo_provider_covers_every_schema():
    from jobprep.llm.demo_provider import DemoProvider
    from jobprep.services.interviews import InterviewPlan
    from jobprep.services.resumes import ResumeProfile

    demo = DemoProvider()
    assert isinstance(demo, LLMProvider)
    assert (await demo.complete_json(REQ, ResumeProfile)).value.seniority == "mid"
    assert (await demo.complete_json(REQ, InterviewPlan)).value.sections
    from jobprep.grading.grader import GradeOut

    assert (await demo.complete_json(REQ, GradeOut)).value.next_focus
