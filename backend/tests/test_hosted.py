"""Hosted mode: accounts, per-user API keys, and one user never seeing another's data."""

from __future__ import annotations

import io
import json
import zipfile

import pytest
from sqlalchemy import select

from jobprep.auth import COOKIE
from jobprep.config import Settings
from jobprep.db.models import Interview, User, UserSecret
from jobprep.main import create_app
from tests.conftest import GOOD_KEY, LocalTestClient, fake_validator
from tests.fixtures import PLAN
from tests.test_m1_flow import drain_turn, setup_interview

SECRET = "x" * 40
PASSWORD = "correct horse battery"


def hosted_settings(tmp_path, **over) -> Settings:
    base = {"data_dir": tmp_path / "data", "mode": "hosted", "secret_key": SECRET,
            "allowed_hosts": ["app.example.com"], "cookie_secure": False}  # fmt: skip
    return Settings(**{**base, **over})


@pytest.fixture
def happ(tmp_path, secrets):
    return create_app(hosted_settings(tmp_path), secrets=secrets, key_validator=fake_validator)


@pytest.fixture
def hclient(happ):
    with LocalTestClient(happ, base_url="http://localhost") as c:
        yield c


@pytest.fixture
def hfake(happ):
    from jobprep.llm.fake_provider import FakeProvider
    from jobprep.llm.types import Capabilities

    provider = FakeProvider(capabilities=Capabilities(web_search=True, structured_output=True))
    happ.state.providers.register("anthropic", provider)
    return provider


def signup(client, email, password=PASSWORD):
    client.cookies.clear()
    r = client.post("/api/auth/signup", json={"email": email, "password": password})
    assert r.status_code == 201, r.text
    return client.cookies.get(COOKIE)


def use(client, token):
    client.cookies.clear()
    client.cookies.set(COOKIE, token)


def test_refuses_to_start_misconfigured(tmp_path):
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app(hosted_settings(tmp_path, secret_key=None))
    with pytest.raises(RuntimeError, match="ALLOWED_HOSTS"):
        create_app(hosted_settings(tmp_path, allowed_hosts=[]))


def test_everything_needs_sign_in(hclient):
    me = hclient.get("/api/auth/me").json()
    assert me == {"mode": "hosted", "signup_open": True, "user": None}
    for path in ("/api/interviews", "/api/jobs", "/api/settings/api-key", "/api/usage/summary",
                 "/api/data/export", "/api/resumes/active", "/api/settings/voice"):  # fmt: skip
        assert hclient.get(path).status_code == 401, path
    assert hclient.get("/api/health").status_code == 200


def test_signup_login_logout(happ, hclient):
    r = hclient.post("/api/auth/signup", json={"email": "Ada@Example.com", "password": PASSWORD})
    assert r.status_code == 201
    cookie = r.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie
    assert r.json()["user"]["email"] == "ada@example.com"
    assert hclient.get("/api/interviews").status_code == 200

    bad = [({"email": "ada@example.com", "password": PASSWORD}, 409),
           ({"email": "not-an-email", "password": PASSWORD}, 422),
           ({"email": "b@example.com", "password": "short"}, 422)]  # fmt: skip
    for body, code in bad:
        assert hclient.post("/api/auth/signup", json=body).status_code == code

    assert hclient.post("/api/auth/logout").status_code == 204
    assert hclient.get("/api/interviews").status_code == 401
    wrong = hclient.post("/api/auth/login", json={"email": "ada@example.com", "password": "nope"})
    assert wrong.status_code == 401 and wrong.json()["detail"] == "Wrong email or password."
    missing = hclient.post("/api/auth/login", json={"email": "x@example.com", "password": "nope"})
    assert missing.json()["detail"] == "Wrong email or password."  # no account enumeration
    ok = hclient.post("/api/auth/login", json={"email": "ADA@example.com", "password": PASSWORD})
    assert ok.status_code == 200 and hclient.get("/api/interviews").status_code == 200

    with happ.state.db.session_factory() as db:
        user = db.scalars(select(User)).one()
        assert user.password_hash and PASSWORD not in user.password_hash


def test_login_is_rate_limited(hclient):
    signup(hclient, "ada@example.com")
    body = {"email": "ada@example.com", "password": "wrong password"}
    codes = [hclient.post("/api/auth/login", json=body).status_code for _ in range(11)]
    assert codes[:10] == [401] * 10 and codes[10] == 429


def test_signups_can_be_closed(tmp_path):
    app = create_app(hosted_settings(tmp_path, signup_open=False))
    with LocalTestClient(app, base_url="http://localhost") as c:
        assert c.get("/api/auth/me").json()["signup_open"] is False
        body = {"email": "a@example.com", "password": PASSWORD}
        assert c.post("/api/auth/signup", json=body).status_code == 403


def test_api_keys_are_per_user_and_encrypted(happ, hclient):
    a = signup(hclient, "a@example.com")
    assert hclient.put("/api/settings/api-key", json={"api_key": GOOD_KEY}).json()["configured"]
    b = signup(hclient, "b@example.com")
    assert hclient.get("/api/settings/api-key").json()["configured"] is False
    use(hclient, a)
    assert hclient.get("/api/settings/api-key").json()["configured"] is True
    with happ.state.db.session_factory() as db:
        row = db.scalars(select(UserSecret)).one()
        assert GOOD_KEY not in row.ciphertext
    # The provider each user gets reads their own key.
    from jobprep.deps import providers_for
    from jobprep.secrets import ANTHROPIC_KEY

    with happ.state.db.session_factory() as db:
        users = {u.email: u for u in db.scalars(select(User))}

        class Conn:
            app = happ

        assert (
            providers_for(Conn, db, users["a@example.com"]).secrets.get(ANTHROPIC_KEY) == GOOD_KEY
        )
        assert providers_for(Conn, db, users["b@example.com"]).secrets.get(ANTHROPIC_KEY) is None
    use(hclient, b)


def test_users_cannot_see_each_other(happ, hclient, hfake):
    a = signup(hclient, "a@example.com")
    iv = setup_interview(hclient, hfake)
    hfake.json_replies = [PLAN]
    hfake.replies = ["Hello."]
    with hclient.websocket_connect(f"/api/interviews/{iv['id']}/ws") as ws:
        ws.receive_json()
        ws.send_json({"type": "start"})
        drain_turn(ws)

    signup(hclient, "b@example.com")
    assert hclient.get("/api/interviews").json() == []
    assert hclient.get("/api/jobs").json() == []
    assert hclient.get(f"/api/interviews/{iv['id']}").status_code == 404
    assert hclient.get("/api/resumes/active").json() is None
    assert hclient.get("/api/usage/summary").json()["all_time_usd"] == 0
    with hclient.websocket_connect(f"/api/interviews/{iv['id']}/ws") as ws:
        assert ws.receive_json() == {"type": "error", "message": "Interview not found."}

    export = hclient.get("/api/data/export")
    data = json.loads(zipfile.ZipFile(io.BytesIO(export.content)).read("data.json"))
    assert data["user"][0]["email"] == "b@example.com" and data["interviews"] == []
    assert "password_hash" not in data["user"][0]
    assert hclient.request("DELETE", "/api/data", json={"confirm": "DELETE"}).status_code == 204

    use(hclient, a)  # B's "delete all" didn't touch A
    assert len(hclient.get("/api/interviews").json()) == 1
    assert hclient.get("/api/resumes/active").json() is not None
    export = hclient.get("/api/data/export")
    names = zipfile.ZipFile(io.BytesIO(export.content)).namelist()
    assert "data.json" in names and any(n.startswith("resumes/") for n in names)


def test_server_side_features_are_off(hclient):
    signup(hclient, "a@example.com")
    assert hclient.get("/api/local/status").status_code == 404
    assert hclient.post("/api/voice/install").status_code == 404
    assert hclient.post("/api/voice/speak", json={"text": "hi"}).status_code == 404
    status = hclient.get("/api/voice/status").json()
    assert status["tts_installed"] is False and status["stt_downloaded"] is False
    local = {"interviewer_turn": {"provider": "ollama", "model": "qwen3:8b"}}
    assert hclient.put("/api/settings/models", json=local).status_code == 422


def test_delete_account(happ, hclient, hfake):
    signup(hclient, "a@example.com")
    setup_interview(hclient, hfake)
    wrong = hclient.request("DELETE", "/api/auth/account", json={"password": "nope"})
    assert wrong.status_code == 401
    ok = hclient.request("DELETE", "/api/auth/account", json={"password": PASSWORD})
    assert ok.status_code == 204
    assert hclient.get("/api/interviews").status_code == 401
    with happ.state.db.session_factory() as db:
        assert db.scalars(select(User)).all() == []
        assert db.scalars(select(Interview)).all() == []
    assert not any((happ.state.settings.resumes_dir).iterdir())


def test_hsts_when_https(tmp_path):
    app = create_app(hosted_settings(tmp_path, cookie_secure=True))
    with LocalTestClient(app, base_url="http://localhost") as c:
        r = c.get("/api/health")
        assert "max-age" in r.headers["strict-transport-security"]
        signup_r = c.post("/api/auth/signup", json={"email": "a@example.com", "password": PASSWORD})
        assert "Secure" in signup_r.headers["set-cookie"]


def test_local_mode_has_no_accounts(client):
    me = client.get("/api/auth/me").json()
    assert me["mode"] == "local" and me["user"]["name"] == "Me"
    body = {"email": "a@example.com", "password": PASSWORD}
    assert client.post("/api/auth/login", json=body).status_code == 404
    assert "strict-transport-security" not in client.get("/api/health").headers
