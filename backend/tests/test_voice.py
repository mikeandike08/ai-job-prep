"""Voice: Kokoro client/manager (mocked HTTP), transcription, settings, recordings."""

from __future__ import annotations

import json

import httpx
import pytest

from jobprep.voice.kokoro import KokoroService, VoiceServiceError
from jobprep.voice.stt import vocabulary_prompt
from tests.fixtures import PLAN
from tests.test_m1_flow import drain_turn, setup_interview


class FakeKokoro:
    def __init__(self, healthy=True):
        self.healthy = healthy
        self.requests: list[dict] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content or b"{}")
        self.requests.append({"path": request.url.path, **body})
        if not self.healthy:
            raise httpx.ConnectError("down")
        if request.url.path == "/health":
            return httpx.Response(200, json={"status": "healthy"})
        if request.url.path == "/v1/audio/voices":
            return httpx.Response(200, json={"voices": [
                {"id": "af_bella", "overall_grade": "A-"}, {"id": "af_heart", "overall_grade": "A"},
                {"id": "jf_alpha", "overall_grade": "C"}, {"id": "bm_george"},
            ]})  # fmt: skip
        if request.url.path == "/v1/audio/speech":
            return httpx.Response(
                200, content=b"ID3fake-mp3", headers={"content-type": "audio/mpeg"}
            )
        return httpx.Response(404)

    def service(self, tmp_path) -> KokoroService:
        client = httpx.AsyncClient(transport=httpx.MockTransport(self.handler))
        return KokoroService(tmp_path / "kokoro", external_url="http://kokoro.test", client=client)


class FakeSTT:
    model_name = "fake"

    def __init__(self, text="I used Redis for caching."):
        self.text, self.calls = text, []

    def is_downloaded(self) -> bool:
        return True

    async def transcribe(self, audio: bytes, prompt: str | None = None) -> str:
        self.calls.append((audio, prompt))
        return self.text


@pytest.fixture
def kokoro(app, tmp_path) -> FakeKokoro:
    fake = FakeKokoro()
    app.state.kokoro = fake.service(tmp_path)
    return fake


@pytest.fixture
def stt(app) -> FakeSTT:
    fake = FakeSTT()
    app.state.stt = fake
    return fake


def test_vocabulary_prompt():
    p = vocabulary_prompt(
        ["Kafka", "Redis", " "],
        "## Technical focus areas\nGo, gRPC and PostgreSQL. About the role.",
    )
    assert p.startswith("Software engineering interview. Terms: Kafka, Redis")
    assert "gRPC" in p and "PostgreSQL" in p
    assert "About" not in p and "Technical" not in p
    assert len(vocabulary_prompt([f"Term{i}" for i in range(500)])) <= 600


async def test_managed_service_not_installed(tmp_path):
    def refuse(_):
        raise httpx.ConnectError("x")

    client = httpx.AsyncClient(transport=httpx.MockTransport(refuse))
    svc = KokoroService(tmp_path / "k", client=client)
    st = await svc.status()
    assert st.managed and not st.installed and not st.running
    with pytest.raises(VoiceServiceError) as e:
        await svc.ensure_running()
    assert "Install voice" in e.value.user_message


def test_status_voices_and_speak(client, kokoro, stt):
    st = client.get("/api/voice/status").json()
    assert st["tts_running"] and st["tts_installed"] and not st["tts_managed"]
    assert st["tts_detail"] == "Voice is ready." and st["stt_downloaded"]
    voices = client.get("/api/voice/voices").json()
    assert [v["id"] for v in voices] == [
        "af_heart",
        "af_bella",
        "bm_george",
    ]  # English, graded first

    r = client.post("/api/voice/speak", json={"text": "Hello there."})
    assert r.status_code == 200 and r.headers["content-type"] == "audio/mpeg"
    assert r.content == b"ID3fake-mp3"
    sent = [q for q in kokoro.requests if q["path"] == "/v1/audio/speech"][-1]
    assert sent["voice"] == "af_heart" and sent["speed"] == 1.0 and sent["input"] == "Hello there."


def test_voice_settings_round_trip(client, kokoro):
    assert client.get("/api/settings/voice").json()["voice"] == "af_heart"
    new = {"voice": "bm_george", "speech_speed": 1.2, "stt_mode": "push_to_talk",
           "record_audio_default": True}  # fmt: skip
    assert client.put("/api/settings/voice", json=new).json() == new
    assert client.get("/api/settings/voice").json() == new
    client.post("/api/voice/speak", json={"text": "Hi."})
    assert kokoro.requests[-1]["voice"] == "bm_george" and kokoro.requests[-1]["speed"] == 1.2
    bad = {**new, "voice": "../etc"}
    assert client.put("/api/settings/voice", json=bad).status_code == 422


def test_speak_when_voice_down(client, app, tmp_path):
    down = FakeKokoro(healthy=False)
    app.state.kokoro = down.service(tmp_path)
    r = client.post("/api/voice/speak", json={"text": "Hi."})
    assert r.status_code == 503 and "voice service" in r.json()["detail"]


def test_transcribe_with_vocab_and_recording(app, client, fake, stt, settings):
    iv = setup_interview(client, fake)  # resume skills: Python, PostgreSQL, Kafka
    with app.state.db.session_factory() as db:
        from jobprep.db.models import Interview

        db.get(Interview, iv["id"]).record_audio = True
        db.commit()

    r = client.post(
        f"/api/interviews/{iv['id']}/transcribe",
        files={"file": ("a.webm", b"fake-audio", "audio/webm;codecs=opus")},
    )
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["text"] == "I used Redis for caching."
    assert out["audio_ref"].endswith(".webm")
    audio, prompt = stt.calls[0]
    assert audio == b"fake-audio" and "Kafka" in prompt and "PostgreSQL" in prompt
    assert (settings.recordings_dir / iv["id"] / out["audio_ref"]).read_bytes() == b"fake-audio"

    # The answer links the recording to the candidate turn; bogus refs are ignored.
    fake.json_replies = [PLAN]
    fake.replies = ["Hello, tell me about yourself.", "Why Redis?", "And then?"]
    with client.websocket_connect(f"/api/interviews/{iv['id']}/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "start"})
        drain_turn(ws)
        ws.send_json({"type": "answer", "text": out["text"], "audio_ref": out["audio_ref"]})
        drain_turn(ws)
        ws.send_json({"type": "answer", "text": "x", "audio_ref": "../../secrets.txt"})
        drain_turn(ws)
    from jobprep.db.models import InterviewTurn

    with app.state.db.session_factory() as db:
        turns = db.query(InterviewTurn).filter_by(interview_id=iv["id"], speaker="candidate")
        paths = [t.audio_path for t in turns.order_by(InterviewTurn.seq)]
    assert paths[0].endswith(out["audio_ref"]) and paths[1] is None


def test_transcribe_without_recording_and_errors(client, fake, stt):
    iv = setup_interview(client, fake)
    files = {"file": ("a.webm", b"audio", "audio/webm")}
    assert (
        client.post(f"/api/interviews/{iv['id']}/transcribe", files=files).json()["audio_ref"]
        is None
    )
    empty = {"file": ("a.webm", b"", "audio/webm")}
    assert client.post(f"/api/interviews/{iv['id']}/transcribe", files=empty).status_code == 400
    assert client.post("/api/interviews/nope/transcribe", files=files).status_code == 404
