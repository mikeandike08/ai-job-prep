"""API key storage in the OS keychain (ADR-002). Never in SQLite, never logged."""

from __future__ import annotations

import contextlib
from typing import Protocol

import keyring
import keyring.errors

ANTHROPIC_KEY = "anthropic_api_key"


class SecretStore(Protocol):
    def get(self, name: str) -> str | None: ...
    def set(self, name: str, value: str) -> None: ...
    def delete(self, name: str) -> None: ...


class KeyringStore:
    """macOS Keychain / Windows Credential Manager / Secret Service via `keyring`."""

    def __init__(self, service: str) -> None:
        self.service = service

    def get(self, name: str) -> str | None:
        return keyring.get_password(self.service, name)

    def set(self, name: str, value: str) -> None:
        keyring.set_password(self.service, name, value)

    def delete(self, name: str) -> None:
        with contextlib.suppress(keyring.errors.PasswordDeleteError):
            keyring.delete_password(self.service, name)


class MemoryStore:
    """For tests."""

    def __init__(self) -> None:
        self._data: dict[str, str] = {}

    def get(self, name: str) -> str | None:
        return self._data.get(name)

    def set(self, name: str, value: str) -> None:
        self._data[name] = value

    def delete(self, name: str) -> None:
        self._data.pop(name, None)


def mask(key: str) -> str:
    """Show only enough of a key to recognise it."""
    return f"{key[:7]}…{key[-4:]}" if len(key) > 12 else "…"
