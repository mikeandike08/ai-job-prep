from tests.conftest import GOOD_KEY


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert r.json()["database"] == "ok"


def test_api_key_lifecycle(client, secrets):
    assert client.get("/api/settings/api-key").json() == {"configured": False, "masked": None}

    r = client.put("/api/settings/api-key", json={"api_key": "sk-ant-wrong-key-000000"})
    assert r.status_code == 400
    assert "rejected" in r.json()["detail"]
    assert secrets.get("anthropic_api_key") is None

    r = client.put("/api/settings/api-key", json={"api_key": f"  {GOOD_KEY}  "})
    assert r.status_code == 200
    body = r.json()
    assert body["configured"] is True
    assert GOOD_KEY not in body["masked"]  # never echo the full key
    assert secrets.get("anthropic_api_key") == GOOD_KEY

    assert client.delete("/api/settings/api-key").status_code == 204
    assert client.get("/api/settings/api-key").json()["configured"] is False


def test_api_key_too_short(client):
    assert client.put("/api/settings/api-key", json={"api_key": "abc"}).status_code == 422


def test_task_models_defaults_and_override(client):
    models = client.get("/api/settings/models").json()
    assert models["interviewer_turn"] == {
        "provider": "anthropic",
        "model": "claude-opus-5-5",
        "effort": "low",
    }
    r = client.put(
        "/api/settings/models",
        json={"interviewer_turn": {"provider": "anthropic", "model": "claude-haiku-5-5"}},
    )
    assert r.status_code == 200
    assert r.json()["interviewer_turn"]["model"] == "claude-haiku-5-5"
    assert r.json()["grade_report"]["model"] == "claude-opus-5-5"
    assert client.get("/api/settings/models").json()["interviewer_turn"]["model"] == (
        "claude-haiku-5-5"
    )


def test_unknown_task_rejected(client):
    r = client.put("/api/settings/models", json={"nope": {"provider": "anthropic"}})
    assert r.status_code == 422


def test_file_secret_store(tmp_path):
    import os
    import stat

    from jobprep.secrets import FileStore

    store = FileStore(tmp_path / "d" / "secrets.json")
    assert store.get("k") is None
    store.set("k", "v1")
    store.set("other", "x")
    assert store.get("k") == "v1"
    if os.name != "nt":
        assert stat.S_IMODE((tmp_path / "d" / "secrets.json").stat().st_mode) == 0o600
    store.delete("k")
    assert store.get("k") is None and store.get("other") == "x"
    store.delete("missing")


def test_file_backend_selected_by_setting(tmp_path):
    from jobprep.config import Settings
    from jobprep.main import create_app
    from jobprep.secrets import FileStore

    app = create_app(Settings(data_dir=tmp_path, secrets_backend="file"))
    assert isinstance(app.state.secrets, FileStore)
