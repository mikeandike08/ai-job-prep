from __future__ import annotations

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from jobprep.config import Settings
from jobprep.llm.fake_provider import FakeProvider
from jobprep.llm.types import Capabilities, HealthStatus
from jobprep.main import create_app
from jobprep.secrets import MemoryStore

GOOD_KEY = "sk-ant-test-good-key-123456"


class LocalTestClient(TestClient):
    """TestClient whose WebSocket handshakes say Host: localhost like a real browser would
    (Starlette's client always sends 'testserver', which the DNS-rebinding guard rejects),
    with the session cookie attached."""

    def websocket_connect(self, url, subprotocols=None, **kwargs):
        headers = {"host": "localhost", **(kwargs.pop("headers", None) or {})}
        # Browsers send cookies on the handshake; Starlette's test client doesn't.
        jar = "; ".join(f"{k}={v}" for k, v in self.cookies.items())
        if jar and "cookie" not in headers:
            headers["cookie"] = jar
        return super().websocket_connect(url, subprotocols, headers=headers, **kwargs)


async def fake_validator(key: str) -> HealthStatus:
    if key == GOOD_KEY:
        return HealthStatus(True, "API key is valid.")
    return HealthStatus(False, "The API key was rejected. Check it in Settings.")


@pytest.fixture(autouse=True)
def _fresh_postgres():
    """With JOBPREP_DATABASE_URL set (CI's Postgres job), every Settings() in the tests uses
    that database: start each test from an empty schema. SQLite runs need nothing."""
    url = os.environ.get("JOBPREP_DATABASE_URL")
    if not url:
        yield
        return
    from sqlalchemy import create_engine, text

    from jobprep.config import normalize_database_url

    engine = create_engine(normalize_database_url(url))
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    engine.dispose()
    yield


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(data_dir=tmp_path / "data", keyring_service="ai-job-prep-tests")


@pytest.fixture
def secrets() -> MemoryStore:
    return MemoryStore()


@pytest.fixture
def app(settings, secrets):
    return create_app(settings, secrets=secrets, key_validator=fake_validator)


@pytest.fixture
def client(app) -> Iterator[TestClient]:
    with LocalTestClient(app, base_url="http://localhost") as c:
        yield c


@pytest.fixture
def fake(app) -> FakeProvider:
    """A FakeProvider standing in for Claude on every task."""
    provider = FakeProvider(capabilities=Capabilities(web_search=True, structured_output=True))
    app.state.providers.register("anthropic", provider)
    return provider
