"""Sign-up, sign-in and account deletion (hosted mode only). Vault: ADR-011 Hosted Mode."""

from __future__ import annotations

import re

from fastapi import APIRouter, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from jobprep.api.data import remove_user_files
from jobprep.auth import (
    COOKIE,
    MAX_PASSWORD,
    MIN_PASSWORD,
    end_all_sessions,
    end_session,
    hash_password,
    needs_rehash,
    start_session,
    verify_password,
)
from jobprep.db.models import User, UserSettings
from jobprep.deps import CurrentUser, DbSession, resolve_user

router = APIRouter(prefix="/api/auth", tags=["auth"])

EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,255}\.[^@\s]{2,63}$")


class Me(BaseModel):
    mode: str
    signup_open: bool = False
    user: dict[str, str | None] | None = None


class SignupIn(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(max_length=MAX_PASSWORD)
    name: str = Field(default="", max_length=200)


class LoginIn(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(max_length=MAX_PASSWORD)


class DeleteAccountIn(BaseModel):
    password: str = Field(max_length=MAX_PASSWORD)


def _hosted(request: Request) -> None:
    if not request.app.state.settings.hosted:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Accounts are only used when hosted.")


def _user_json(user: User) -> dict[str, str | None]:
    return {"id": user.id, "name": user.name, "email": user.email}


def _set_cookie(request: Request, response: Response, token: str) -> None:
    s = request.app.state.settings
    response.set_cookie(
        COOKIE,
        token,
        max_age=s.session_days * 86400,
        httponly=True,
        secure=s.cookie_secure,
        samesite="lax",
        path="/",
    )


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "?"


@router.get("/me")
def me(request: Request, db: DbSession) -> Me:
    s = request.app.state.settings
    user = resolve_user(request, db)
    return Me(
        mode=s.mode,
        signup_open=s.hosted and s.signup_open,
        user=_user_json(user) if user else None,
    )


@router.post("/signup", status_code=status.HTTP_201_CREATED)
def signup(body: SignupIn, request: Request, response: Response, db: DbSession) -> Me:
    _hosted(request)
    s = request.app.state.settings
    if not s.signup_open:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Sign-ups are closed right now.")
    if not request.app.state.signup_limiter.allow(db, _client_ip(request)):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many sign-ups. Try again later."
        )
    email = body.email.strip().lower()
    if not EMAIL.match(email):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Enter a valid email.")
    if len(body.password) < MIN_PASSWORD:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Use a password with at least {MIN_PASSWORD} characters.",
        )
    if db.scalars(select(User).where(func.lower(User.email) == email)).first():
        # Same message either way would be nicer for privacy, but people need to know to sign in.
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail="That email already has an account. Sign in instead."
        )
    user = User(name=body.name.strip() or email.split("@")[0], email=email,
                password_hash=hash_password(body.password))  # fmt: skip
    db.add(user)
    db.flush()
    db.add(UserSettings(user_id=user.id))
    token, _ = start_session(db, user, s.session_days)
    db.commit()
    _set_cookie(request, response, token)
    return Me(mode=s.mode, signup_open=s.signup_open, user=_user_json(user))


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, db: DbSession) -> Me:
    _hosted(request)
    s = request.app.state.settings
    email = body.email.strip().lower()
    limiter = request.app.state.login_limiter
    key = f"{_client_ip(request)}|{email}"
    if not limiter.allow(db, key):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts. Wait a few minutes and try again.",
        )
    user = db.scalars(select(User).where(func.lower(User.email) == email)).first()
    if not verify_password(user.password_hash if user else None, body.password) or user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Wrong email or password.")
    limiter.reset(db, key)
    if user.password_hash and needs_rehash(user.password_hash):
        user.password_hash = hash_password(body.password)
    token, _ = start_session(db, user, s.session_days)
    db.commit()
    _set_cookie(request, response, token)
    return Me(mode=s.mode, signup_open=s.signup_open, user=_user_json(user))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, db: DbSession) -> None:
    _hosted(request)
    end_session(db, request.cookies.get(COOKIE))
    db.commit()
    response.delete_cookie(COOKIE, path="/")


@router.delete("/account", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    body: DeleteAccountIn, request: Request, response: Response, db: DbSession, user: CurrentUser
) -> None:
    """Delete the account and everything in it (interviews, files, the stored API key)."""
    _hosted(request)
    if not verify_password(user.password_hash, body.password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Wrong password.")
    remove_user_files(request, db, user)
    end_all_sessions(db, user.id)
    db.delete(user)  # everything else cascades
    db.commit()
    response.delete_cookie(COOKIE, path="/")
