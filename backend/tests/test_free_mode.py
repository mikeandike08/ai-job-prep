"""Free mode: OllamaProvider against a mocked Ollama server, presets, and the local API."""

from __future__ import annotations

import json

import httpx
import pytest
from pydantic import BaseModel

from jobprep.api.local_models import suggested_tier
from jobprep.llm import (
    ChatMessage,
    ChatRequest,
    Done,
    LLMError,
    ProviderUnavailableError,
    Sentence,
    SystemPart,
    TextDelta,
)
from jobprep.llm.ollama_provider import OllamaProvider
from jobprep.llm.routing import detect_preset, preset_task_models


def ndjson(*objs) -> bytes:
    return b"".join(json.dumps(o).encode() + b"\n" for o in objs)


class FakeOllama:
    """Minimal Ollama HTTP API."""

    def __init__(self, chat_replies: list[str] | None = None, models=("qwen3:8b",)):
        self.chat_replies = list(chat_replies or [])
        self.models = list(models)
        self.requests: list[dict] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content or b"{}")
        self.requests.append({"path": request.url.path, **body})
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": m} for m in self.models]})
        if request.url.path == "/api/chat":
            if body["model"] not in self.models:
                return httpx.Response(404, json={"error": "model not found"})
            text = self.chat_replies.pop(0)
            half = len(text) // 2
            return httpx.Response(
                200,
                content=ndjson(
                    {"message": {"content": text[:half]}, "done": False},
                    {"message": {"content": text[half:]}, "done": False},
                    {"done": True, "done_reason": "stop", "prompt_eval_count": 50, "eval_count": 9},
                ),  # fmt: skip
            )
        if request.url.path == "/api/pull":
            self.models.append(body["model"])
            return httpx.Response(
                200,
                content=ndjson(
                    {"status": "pulling manifest"},
                    {"status": "downloading", "total": 100, "completed": 50},
                    {"status": "success"},
                ),
            )
        return httpx.Response(404)

    def provider(self) -> OllamaProvider:
        client = httpx.AsyncClient(transport=httpx.MockTransport(self.handler))
        return OllamaProvider("http://ollama.test", client=client)


REQ = ChatRequest(
    model="qwen3:8b",
    system=[SystemPart(text="base"), SystemPart(text="plan", cache=True)],
    messages=[ChatMessage(role="user", content="Hi")],
)


class Plan(BaseModel):
    name: str
    minutes: int


async def test_stream_chat():
    fake = FakeOllama(["Hello there. How are you today?"])
    events = [e async for e in fake.provider().stream_chat(REQ)]
    assert "".join(e.text for e in events if isinstance(e, TextDelta)) == (
        "Hello there. How are you today?"
    )
    assert [e.text for e in events if isinstance(e, Sentence)] == [
        "Hello there.",
        "How are you today?",
    ]
    done = events[-1]
    assert isinstance(done, Done) and done.cost_usd == 0.0 and done.usage.input_tokens == 50
    body = fake.requests[0]
    assert body["messages"][0] == {"role": "system", "content": "base\n\nplan"}
    assert body["keep_alive"] and body["stream"] is True


async def test_complete_json_retries_once_then_succeeds():
    fake = FakeOllama(["not json", json.dumps({"name": "Intro", "minutes": 3})])
    res = await fake.provider().complete_json(REQ, Plan)
    assert res.value == Plan(name="Intro", minutes=3)
    assert fake.requests[0]["format"]["properties"]["minutes"]["type"] == "integer"
    assert "JSON schema" in fake.requests[0]["messages"][0]["content"]


async def test_complete_json_gives_up():
    fake = FakeOllama(["nope", "still nope"])
    with pytest.raises(LLMError) as err:
        await fake.provider().complete_json(REQ, Plan)
    assert "malformed" in err.value.user_message


async def test_missing_model_and_not_running():
    fake = FakeOllama([], models=())
    with pytest.raises(LLMError) as err:
        [e async for e in fake.provider().stream_chat(REQ)]
    assert "isn't downloaded" in err.value.user_message

    def refuse(_):
        raise httpx.ConnectError("refused")

    down = OllamaProvider(
        "http://ollama.test", client=httpx.AsyncClient(transport=httpx.MockTransport(refuse))
    )
    with pytest.raises(ProviderUnavailableError):
        await down.list_models()
    status = await down.check_ready()
    assert not status.ok and "isn't running" in status.detail


def test_presets_round_trip():
    best = preset_task_models("best", None)
    assert detect_preset(best) == "best"
    hybrid = preset_task_models("hybrid", "qwen3:8b")
    assert hybrid["interviewer_turn"].provider == "ollama"
    assert hybrid["grade_report"].provider == "anthropic"
    assert hybrid["persona_build"].provider == "anthropic"  # keeps web research
    assert detect_preset(hybrid) == "hybrid"
    free = preset_task_models("free", "qwen3:8b")
    assert {m.provider for m in free.values()} == {"ollama"}
    assert detect_preset(free) == "free"
    with pytest.raises(ValueError):
        preset_task_models("free", None)


def test_suggested_tier():
    assert suggested_tier(15.9)["min_ram_gb"] == 16
    assert suggested_tier(64)["min_ram_gb"] == 32
    assert suggested_tier(8)["min_ram_gb"] == 0
    assert suggested_tier(None)["models"]


# ---- API ------------------------------------------------------------------------


@pytest.fixture
def ollama(app) -> FakeOllama:
    fake = FakeOllama(["Hi, I'm Sam. Tell me about yourself."])
    app.state.providers.register("ollama", fake.provider())
    return fake


def test_local_status_pull_and_preset(client, ollama):
    s = client.get("/api/local/status").json()
    assert s["running"] is True and s["installed"] == ["qwen3:8b"]
    assert s["suggested"] and s["preset"] == "best"

    with client.stream("POST", "/api/local/pull", json={"model": "qwen3:14b"}) as r:
        lines = [json.loads(line) for line in r.iter_lines() if line]
    assert lines[-1]["status"] == "success"
    assert client.post("/api/local/pull", json={"model": "bad name!"}).status_code == 422

    r = client.put("/api/local/preset", json={"preset": "free", "local_model": "qwen3:8b"})
    assert r.status_code == 200
    assert client.get("/api/local/status").json()["preset"] == "free"
    assert client.get("/api/settings/models").json()["grade_report"]["provider"] == "ollama"
    assert client.put("/api/local/preset", json={"preset": "hybrid"}).status_code == 422


def test_free_mode_interview_needs_no_api_key(client, ollama, secrets):
    """Free preset runs persona (JD-only), plan and interviewer locally, with no key set."""
    from tests.fixtures import PERSONA_MD, PLAN

    assert secrets.get("anthropic_api_key") is None
    client.put("/api/local/preset", json={"preset": "free", "local_model": "qwen3:8b"})
    ollama.chat_replies = [PERSONA_MD, json.dumps(PLAN), "Hi, I'm Sam. Tell me about yourself."]
    job = client.post("/api/jobs", json={"company": "Acme", "description": "APIs"}).json()
    iv = client.post(
        "/api/interviews",
        json={"job_id": job["id"], "type": "behavioral", "difficulty": "easy",
              "planned_minutes": 15},
    )  # fmt: skip
    assert iv.status_code == 201, iv.text
    persona_req = ollama.requests[0]
    assert "no web access" in persona_req["messages"][0]["content"]
    with client.websocket_connect(f"/api/interviews/{iv.json()['id']}/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "start"})
        while (m := ws.receive_json())["type"] not in ("turn", "error"):
            pass
    assert m["type"] == "turn" and m["turn"]["text"].startswith("Hi, I'm Sam")
