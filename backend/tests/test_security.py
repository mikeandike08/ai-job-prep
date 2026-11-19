"""Local-only protections: DNS rebinding, cross-site WebSockets/posts, security headers."""

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from jobprep.config import Settings
from jobprep.main import create_app
from tests.fixtures import PLAN
from tests.test_m1_flow import setup_interview


@pytest.mark.parametrize("host", ["localhost:8000", "127.0.0.1:5173", "[::1]:8000", "localhost"])
def test_loopback_hosts_allowed(client, host):
    r = client.get("/api/health", headers={"Host": host})
    assert r.status_code == 200
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    # Cross-origin isolation (browser voice uses threads): COOP + COEP on every response.
    assert r.headers["cross-origin-opener-policy"] == "same-origin"
    assert r.headers["cross-origin-embedder-policy"] == "require-corp"
    assert "content-security-policy" not in r.headers  # API responses don't need it


@pytest.mark.parametrize("host", ["evil.example", "evil.example:8000", "127.0.0.1.evil.example"])
def test_dns_rebinding_blocked(client, host):
    r = client.get("/api/resumes/active", headers={"Host": host})
    assert r.status_code == 403 and r.json()["detail"] == "host not allowed"


def test_extra_allowed_host(tmp_path, secrets):
    app = create_app(Settings(data_dir=tmp_path, allowed_hosts=["jobprep.lan"]), secrets=secrets)
    with TestClient(app, base_url="http://jobprep.lan") as c:
        assert c.get("/api/health").status_code == 200


def test_cross_site_writes_blocked(client):
    evil = {"Origin": "https://evil.example"}
    r = client.put("/api/settings/voice", headers=evil, json={"voice": "x"})
    assert r.status_code == 403 and "cross-origin" in r.json()["detail"]
    r = client.request("DELETE", "/api/data", headers=evil, json={"confirm": "DELETE"})
    assert r.status_code == 403
    # Reads aren't blocked by Origin (CORS already stops the page from reading them).
    assert client.get("/api/health", headers=evil).status_code == 200
    # Same origin, the Vite dev origin, and no Origin at all are fine.
    ok = {
        "voice": "af_heart",
        "speech_speed": 1.0,
        "stt_mode": "auto",
        "record_audio_default": False,
    }
    for headers in ({"Origin": "http://localhost"}, {"Origin": "http://localhost:5173"}, {}):
        assert client.put("/api/settings/voice", headers=headers, json=ok).status_code == 200


def test_cross_site_websocket_blocked(client, fake):
    iv = setup_interview(client, fake)
    url = f"/api/interviews/{iv['id']}/ws"
    evil = {"Origin": "https://evil.example"}
    with pytest.raises(WebSocketDisconnect) as e, client.websocket_connect(url, headers=evil) as ws:
        ws.receive_json()
    assert e.value.code == 1008
    with (
        pytest.raises(WebSocketDisconnect),
        client.websocket_connect(url, headers={"host": "evil.example"}) as ws,
    ):
        ws.receive_json()
    fake.json_replies = [PLAN]
    with client.websocket_connect(url, headers={"Origin": "http://localhost"}) as ws:
        assert ws.receive_json()["type"] == "history"


def test_csp_on_frontend(tmp_path, secrets):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html></html>")
    (dist / "assets" / "w.js").write_text("1")
    app = create_app(Settings(data_dir=tmp_path / "d", static_dir=dist), secrets=secrets)
    with TestClient(app, base_url="http://localhost") as c:
        for path in ("/", "/assets/w.js"):
            csp = c.get(path).headers["content-security-policy"]
            assert "default-src 'self'" in csp and "connect-src 'self'" in csp
            assert "frame-ancestors 'none'" in csp
