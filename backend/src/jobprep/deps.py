"""FastAPI dependencies: DB session, current user, providers, secrets."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from jobprep.db.base import Database
from jobprep.db.models import User, UserSettings
from jobprep.llm.routing import ProviderFactory
from jobprep.llm.types import HealthStatus
from jobprep.secrets import SecretStore

KeyValidator = Callable[[str], Awaitable[HealthStatus]]


def get_db(request: Request) -> Iterator[Session]:
    db: Database = request.app.state.db
    yield from db.session()


def get_secrets(request: Request) -> SecretStore:
    return request.app.state.secrets


def get_providers(request: Request) -> ProviderFactory:
    return request.app.state.providers


def get_key_validator(request: Request) -> KeyValidator:
    return request.app.state.key_validator


def get_user(db: Annotated[Session, Depends(get_db)]) -> User:
    """Single local user for now (accounts later): the first user row."""
    user = db.scalars(select(User).order_by(User.created_at)).first()
    assert user is not None, "default user is created at startup"
    return user


def ensure_default_user(db: Database) -> None:
    with db.session_factory() as s:
        user = s.scalars(select(User)).first()
        if user is None:
            user = User(name="Me")
            s.add(user)
            s.flush()
        if s.get(UserSettings, user.id) is None:
            s.add(UserSettings(user_id=user.id))
        s.commit()


DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_user)]
Secrets = Annotated[SecretStore, Depends(get_secrets)]
Providers = Annotated[ProviderFactory, Depends(get_providers)]
Validator = Annotated[KeyValidator, Depends(get_key_validator)]
