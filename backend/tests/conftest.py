from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from jobprep.config import Settings
from jobprep.llm.types import HealthStatus
from jobprep.main import create_app
from jobprep.secrets import MemoryStore

GOOD_KEY = "sk-ant-test-good-key-123456"


async def fake_validator(key: str) -> HealthStatus:
    if key == GOOD_KEY:
        return HealthStatus(True, "API key is valid.")
    return HealthStatus(False, "The API key was rejected. Check it in Settings.")


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(data_dir=tmp_path / "data", keyring_service="ai-job-prep-tests")


@pytest.fixture
def secrets() -> MemoryStore:
    return MemoryStore()


@pytest.fixture
def client(settings, secrets) -> Iterator[TestClient]:
    app = create_app(settings, secrets=secrets, key_validator=fake_validator)
    with TestClient(app) as c:
        yield c
