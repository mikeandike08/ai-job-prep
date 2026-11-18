"""FastAPI dependencies: DB session, current user, providers, secrets."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Iterator
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.requests import HTTPConnection
from sqlalchemy import select
from sqlalchemy.orm import Session

from jobprep.auth import COOKIE, DbSecretStore, user_for_token
from jobprep.db.base import Database
from jobprep.db.models import User, UserSettings
from jobprep.llm.routing import ProviderFactory
from jobprep.llm.types import HealthStatus
from jobprep.secrets import SecretStore

KeyValidator = Callable[[str], Awaitable[HealthStatus]]


def get_db(conn: HTTPConnection) -> Iterator[Session]:
    db: Database = conn.app.state.db
    yield from db.session()


def resolve_user(conn: HTTPConnection, db: Session) -> User | None:
    """Local mode: the single user. Hosted mode: whoever the session cookie belongs to."""
    if not conn.app.state.settings.hosted:
        return db.scalars(select(User).order_by(User.created_at)).first()
    return user_for_token(db, conn.cookies.get(COOKIE))


def get_user(conn: HTTPConnection, db: Annotated[Session, Depends(get_db)]) -> User:
    user = resolve_user(conn, db)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Please sign in.")
    return user


def get_secrets(
    conn: HTTPConnection,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_user)],
) -> SecretStore:
    """Local: the OS keychain (or Docker's secret file). Hosted: this user's encrypted keys."""
    return secrets_for(conn, db, user)


def secrets_for(conn: HTTPConnection, db: Session, user: User) -> SecretStore:
    if conn.app.state.settings.hosted:
        return DbSecretStore(db, user.id, conn.app.state.cipher)
    return conn.app.state.secrets


def providers_for(conn: HTTPConnection, db: Session, user: User) -> ProviderFactory:
    factory: ProviderFactory = conn.app.state.providers
    if conn.app.state.settings.hosted:
        return factory.with_secrets(secrets_for(conn, db, user))
    return factory


def get_providers(
    conn: HTTPConnection,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_user)],
) -> ProviderFactory:
    return providers_for(conn, db, user)


def local_only(conn: HTTPConnection) -> None:
    """Features that run on the server's own machine (local models, the voice engines)."""
    if conn.app.state.settings.hosted:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not available on the hosted app.")


def get_key_validator(request: Request) -> KeyValidator:
    return request.app.state.key_validator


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
LocalOnly = Depends(local_only)
