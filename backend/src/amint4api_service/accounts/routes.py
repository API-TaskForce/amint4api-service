from fastapi import APIRouter, Request, Response

from ..db import Db
from ..errors import ApiError, responses
from ..models import User
from ..security import (
    COOKIE,
    CurrentUser,
    check_attempts,
    check_password,
    close_session,
    close_sessions,
    forget_cookie,
    hash_password,
    open_session,
    record_attempt,
)
from ..service import current_settings
from . import service
from .schemas import Budget, Credentials, Me, MeUpdate, Registration

auth = APIRouter(tags=["Accounts"])
me = APIRouter(tags=["Settings"])


def _me(user: User) -> Me:
    # Provider keys and the spending of the extractions come in phase 6.
    total = float(user.budget_usd)
    budget = Budget(total_usd=total, spent_usd=0, reserved_usd=0, available_usd=total) if user.sponsored else None
    return Me(username=user.username, email=user.email, role=user.role, can_extract_with=[], budget=budget)


def _address(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@auth.post(
    "/auth/register",
    operation_id="register",
    summary="Create an account and log in",
    status_code=201,
    responses=responses(403, 409, 422, 429),
)
def register(data: Registration, request: Request, response: Response, db: Db) -> Me:
    if not current_settings(db).registration_open:
        raise ApiError(403, "registration_closed", "Registration is closed. Ask the administrator for an account.")
    key = f"register:{_address(request)}"
    check_attempts(db, {key: 20})
    record_attempt(db, key)
    user = service.save(
        db,
        User(username=data.username, email=data.email, password_hash=hash_password(data.password.get_secret_value())),
    )
    open_session(db, response, user)
    return _me(user)


@auth.post(
    "/auth/login",
    operation_id="login",
    summary="Log in. The session goes in a cookie",
    responses=responses(401, 422, 429),
)
def login(data: Credentials, request: Request, response: Response, db: Db) -> Me:
    address = _address(request)
    pair, all_of_it = f"login:{address}:{data.username.strip().lower()[:320]}", f"login:{address}"
    # The second one is wide: a whole university can share one address.
    check_attempts(db, {pair: 10, all_of_it: 100})
    user = service.by_login(db, data.username)
    if not check_password(user, data.password.get_secret_value()) or not user.active:
        record_attempt(db, pair, all_of_it)
        raise ApiError(401, "wrong_credentials", "The user or the password are not correct.")
    open_session(db, response, user)
    return _me(user)


@auth.post("/auth/logout", operation_id="logout", summary="Log out", status_code=204, responses=responses(401))
def logout(user: CurrentUser, request: Request, response: Response, db: Db) -> None:
    close_session(db, request.cookies.get(COOKIE, ""))
    forget_cookie(response)


@me.get("/me", operation_id="getMe", summary="The account in use", responses=responses(401))
def get_me(user: CurrentUser) -> Me:
    return _me(user)


@me.patch(
    "/me", operation_id="updateMe", summary="Change the email or the password", responses=responses(401, 409, 422)
)
def update_me(data: MeUpdate, user: CurrentUser, request: Request, db: Db) -> Me:
    key = f"password:{user.id}"
    check_attempts(db, {key: 10})
    if not check_password(user, data.current_password.get_secret_value()):
        record_attempt(db, key)
        raise ApiError(401, "wrong_credentials", "The current password is not correct.")
    if data.email is not None:
        user.email = data.email
    if data.new_password is not None:
        user.password_hash = hash_password(data.new_password.get_secret_value())
        close_sessions(db, user, keep=request.cookies.get(COOKIE))
    return _me(service.save(db, user))


@me.delete(
    "/me",
    operation_id="deleteMe",
    summary="Delete the account and its content",
    status_code=204,
    responses=responses(401, 409),
)
def delete_me(user: CurrentUser, response: Response, db: Db) -> None:
    service.keep_an_admin(db, user)
    db.delete(user)
    forget_cookie(response)
