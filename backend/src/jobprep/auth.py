"""Accounts for hosted mode (vault: Decisions/ADR-011 Hosted Mode.md).

- Passwords: Argon2id (argon2-cffi defaults).
- Sessions: a random 256-bit token in an HttpOnly, SameSite=Lax cookie; the database only
  stores its SHA-256, so a database leak doesn't hand out live sessions.
- API keys: each user's own key, encrypted with Fernet under a key derived from the server's
  JOBPREP_SECRET_KEY. Never logged, never returned (only a masked form).
"""

from __future__ import annotations

import base64
import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from jobprep.db.models import AuthAttempt, AuthSession, User, UserSecret

COOKIE = "jobprep_session"
MIN_PASSWORD = 10
MAX_PASSWORD = 256

_hasher = PasswordHasher()
# Verified against when the email doesn't exist, so timing doesn't reveal which emails do.
_DUMMY_HASH = _hasher.hash("not-a-real-password-0000")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(stored: str | None, password: str) -> bool:
    try:
        return _hasher.verify(stored or _DUMMY_HASH, password) and stored is not None
    except (VerificationError, InvalidHashError):
        return False


def needs_rehash(stored: str) -> bool:
    return _hasher.check_needs_rehash(stored)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(db: Session, user: User, days: int) -> tuple[str, datetime]:
    """Create a session; returns (cookie token, expiry). The caller commits."""
    token = secrets.token_urlsafe(32)
    expires = datetime.now(UTC) + timedelta(days=days)
    db.add(AuthSession(user_id=user.id, token_hash=_token_hash(token), expires_at=expires))
    return token, expires


def user_for_token(db: Session, token: str | None) -> User | None:
    if not token:
        return None
    query = select(AuthSession).where(AuthSession.token_hash == _token_hash(token))
    row = db.scalars(query).first()
    if row is None:
        return None
    expires = row.expires_at if row.expires_at.tzinfo else row.expires_at.replace(tzinfo=UTC)
    if expires <= datetime.now(UTC):
        db.delete(row)
        db.commit()
        return None
    return db.get(User, row.user_id)


def end_session(db: Session, token: str | None) -> None:
    if token:
        db.execute(delete(AuthSession).where(AuthSession.token_hash == _token_hash(token)))


def end_all_sessions(db: Session, user_id: str) -> None:
    db.execute(delete(AuthSession).where(AuthSession.user_id == user_id))


# ---- per-user API keys ------------------------------------------------------------------


def make_cipher(secret_key: str) -> Fernet:
    raw = HKDF(
        algorithm=hashes.SHA256(), length=32, salt=None, info=b"jobprep user secrets v1"
    ).derive(secret_key.encode())
    return Fernet(base64.urlsafe_b64encode(raw))


class DbSecretStore:
    """SecretStore for one user, backed by the user_secrets table."""

    def __init__(self, db: Session, user_id: str, cipher: Fernet) -> None:
        self.db, self.user_id, self.cipher = db, user_id, cipher

    def _row(self, name: str) -> UserSecret | None:
        return self.db.scalars(
            select(UserSecret).where(UserSecret.user_id == self.user_id, UserSecret.name == name)
        ).first()

    def get(self, name: str) -> str | None:
        row = self._row(name)
        if row is None:
            return None
        try:
            return self.cipher.decrypt(row.ciphertext.encode()).decode()
        except InvalidToken:
            return None  # server secret changed: the user has to paste the key again

    def set(self, name: str, value: str) -> None:
        token = self.cipher.encrypt(value.encode()).decode()
        row = self._row(name)
        if row is None:
            self.db.add(UserSecret(user_id=self.user_id, name=name, ciphertext=token))
        else:
            row.ciphertext = token
        self.db.commit()

    def delete(self, name: str) -> None:
        row = self._row(name)
        if row is not None:
            self.db.delete(row)
            self.db.commit()


# ---- brute-force protection ---------------------------------------------------------------


class RateLimiter:
    """At most `limit` attempts per key in `window` seconds, counted in the database so
    every server shares them. Keys are hashed; rows older than a day are pruned."""

    def __init__(self, scope: str, limit: int, window: float) -> None:
        self.scope, self.limit, self.window = scope, limit, window

    def _hash(self, key: str) -> str:
        return hashlib.sha256(f"{self.scope}|{key}".encode()).hexdigest()

    def allow(self, db: Session, key: str) -> bool:
        now = datetime.now(UTC)
        h = self._hash(key)
        recent = db.scalar(
            select(func.count())
            .select_from(AuthAttempt)
            .where(
                AuthAttempt.key_hash == h,
                AuthAttempt.created_at > now - timedelta(seconds=self.window),
            )
        )
        if (recent or 0) >= self.limit:
            return False
        db.add(AuthAttempt(key_hash=h, created_at=now))
        db.execute(delete(AuthAttempt).where(AuthAttempt.created_at < now - timedelta(days=1)))
        db.commit()
        return True

    def reset(self, db: Session, key: str) -> None:
        db.execute(delete(AuthAttempt).where(AuthAttempt.key_hash == self._hash(key)))
