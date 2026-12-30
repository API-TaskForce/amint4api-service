"""Passwords, sessions and origin of the requests."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import Depends, Request, Response
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .db import Db
from .errors import ApiError, problem
from .models import AccessKey, LoginAttempt, User, UserSession
from .settings import get_settings

COOKIE = "a4a_session"
_hasher = PasswordHasher()
_NOBODY = _hasher.hash(secrets.token_urlsafe())


# ---------------------------------------------------------------- passwords


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def check_password(user: User | None, password: str) -> bool:
    """It takes the same time if the user does not exist, so that the time does not say it."""
    try:
        _hasher.verify(user.password_hash if user else _NOBODY, password)
    except (VerifyMismatchError, InvalidHashError):
        return False
    return user is not None


# ---------------------------------------------------------------- sessions


def fingerprint(token: str) -> str:
    """Tokens are long and random, so a fast hash is enough. The token itself is never stored."""
    return hashlib.sha256(token.encode()).hexdigest()


def _now() -> datetime:
    return datetime.now(UTC)


def open_session(db: Session, response: Response, user: User) -> None:
    settings, token = get_settings(), secrets.token_urlsafe(32)
    life = timedelta(days=settings.session_days)
    db.execute(delete(UserSession).where(UserSession.expires_at < _now()))
    db.add(UserSession(user_id=user.id, token_hash=fingerprint(token), expires_at=_now() + life))
    response.set_cookie(
        COOKIE,
        token,
        max_age=int(life.total_seconds()),
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )


def close_session(db: Session, token: str) -> None:
    db.execute(delete(UserSession).where(UserSession.token_hash == fingerprint(token)))


def close_sessions(db: Session, user: User, keep: str | None = None) -> None:
    query = delete(UserSession).where(UserSession.user_id == user.id)
    db.execute(query.where(UserSession.token_hash != fingerprint(keep)) if keep else query)


def forget_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE, path="/", httponly=True, samesite="lax", secure=get_settings().cookie_secure)


def optional_user(request: Request, db: Db) -> User | None:
    """The account of the request, or None for a visitor."""
    if "authorization" in request.headers:
        return _user_of_access_key(request.headers["authorization"], db)
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    found = db.execute(
        select(User, UserSession)
        .join(UserSession)
        .where(UserSession.token_hash == fingerprint(token), UserSession.expires_at > _now(), User.active)
    ).one_or_none()
    if found is None:
        return None
    user, session = found
    if session.last_used_at < _now() - timedelta(hours=1):  # not in every request
        session.last_used_at = _now()
        session.expires_at = _now() + timedelta(days=get_settings().session_days)
    return user


def _user_of_access_key(header: str, db: Session) -> User:
    """A wrong key is an error, also where no account is needed: as a visitor, the program would not know why it
    does not see its own Datasheets."""
    scheme, _, token = header.partition(" ")
    found = (
        scheme.lower() == "bearer"
        and db.execute(
            select(User, AccessKey)
            .join(AccessKey)
            .where(AccessKey.token_hash == fingerprint(token.strip()), User.active)
        ).one_or_none()
    )
    if not found:
        raise ApiError(401, "wrong_access_key", "The access key is not valid, or it was revoked.")
    user, key = found
    if key.last_used_at is None or key.last_used_at < _now() - timedelta(minutes=1):  # not in every request
        key.last_used_at = _now()
    return user


def required_user(user: Annotated[User | None, Depends(optional_user)]) -> User:
    if user is None:
        raise ApiError(401, "login_required", "Log in first.")
    return user


def required_session(request: Request, user: Annotated[User, Depends(required_user)]) -> User:
    """For the account, its keys and the administration. If an access key is stolen, who has it cannot keep the
    account, nor create other keys that work after revoking it."""
    if "authorization" in request.headers:
        raise ApiError(403, "session_needed", "This cannot be done with an access key. Log in.")
    return user


def required_admin(user: Annotated[User, Depends(required_session)]) -> User:
    if user.role != "admin":
        raise ApiError(403, "not_allowed", "Only for the administrator.")
    return user


Caller = Annotated[User | None, Depends(optional_user)]
CurrentUser = Annotated[User, Depends(required_user)]
SessionUser = Annotated[User, Depends(required_session)]
Admin = Annotated[User, Depends(required_admin)]


# ---------------------------------------------------------------- repeated attempts

WINDOW = timedelta(minutes=15)


def check_attempts(db: Session, limits: dict[str, int]) -> None:
    """`limits`: how many attempts are allowed for each key in the last 15 minutes."""
    since = _now() - WINDOW
    for key, limit in limits.items():
        n = db.scalar(
            select(func.count())
            .select_from(LoginAttempt)
            .where(LoginAttempt.key == key, LoginAttempt.created_at > since)
        )
        if n >= limit:
            raise ApiError(429, "too_many_attempts", "Too many attempts. Try again in some minutes.")


def record_attempt(db: Session, *keys: str) -> None:
    """Saved at once: the error that comes after it would undo it."""
    db.execute(delete(LoginAttempt).where(LoginAttempt.created_at < _now() - WINDOW))
    db.add_all(LoginAttempt(key=k) for k in keys)
    db.commit()


# ---------------------------------------------------------------- origin


async def same_origin(request: Request, call_next):
    """A page of another site must not act with the session of the user. Browsers always say where a request
    that changes something comes from; programs do not, and they do not have the cookie of the user."""
    origin = request.headers.get("origin")
    if origin and request.method not in ("GET", "HEAD", "OPTIONS"):
        own = f"{request.url.scheme}://{request.headers.get('host', '')}"
        if origin.rstrip("/") not in {own, *get_settings().origins}:
            return problem(403, "other_origin", "The request comes from another site.")
    return await call_next(request)
