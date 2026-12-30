"""Administration of accounts and of the service."""

import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter
from pydantic import EmailStr
from sqlalchemy import func, or_, select

from ..accounts import service as accounts
from ..accounts.schemas import Password, Username
from ..db import Db
from ..errors import NotFound, responses
from ..extractions.budget import total_usage, usage_of
from ..extractions.service import cancel_all
from ..models import User
from ..schemas import Input, Limit, Offset, Page, Schema, Search
from ..security import Admin, close_sessions, hash_password
from ..service import ServiceSettingsOut, ServiceSettingsUpdate, Usd, current_settings
from ..settings import get_settings

router = APIRouter(prefix="/admin", tags=["Administration"])


class AdminUser(Schema):
    id: uuid.UUID
    username: str
    email: str
    role: Literal["user", "admin"]
    active: bool
    sponsored: bool
    budget_usd: float
    spent_usd: float
    reserved_usd: float
    created_at: datetime


class AdminUserInput(Input):
    username: Username
    password: Password
    email: EmailStr
    role: Literal["user", "admin"] = "user"
    active: bool = True
    sponsored: bool = False
    budget_usd: Usd = 0


class AdminUserUpdate(Input):
    email: EmailStr = None
    role: Literal["user", "admin"] = None
    active: bool = None
    sponsored: bool = None
    budget_usd: Usd = None
    password: Password = None


def _out(db: Db, users: list[User]) -> list[AdminUser]:
    used = usage_of(db, users)
    own = [n for n in AdminUser.model_fields if n not in ("spent_usd", "reserved_usd")]
    return [
        AdminUser(**{n: getattr(u, n) for n in own}, spent_usd=used[u.id].spent, reserved_usd=used[u.id].reserved)
        for u in users
    ]


def _user(db: Db, user_id: uuid.UUID) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFound
    return user


@router.get(
    "/users",
    operation_id="adminListUsers",
    summary="Accounts, with their budget and spending",
    responses=responses(401, 403, 422),
)
def list_users(
    admin: Admin,
    db: Db,
    q: Search = None,
    limit: Limit = 20,
    offset: Offset = 0,
) -> Page[AdminUser]:
    query = select(User)
    if q:
        query = query.where(or_(User.username.icontains(q, autoescape=True), User.email.icontains(q, autoescape=True)))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    users = db.scalars(query.order_by(func.lower(User.username)).limit(limit).offset(offset)).all()
    return Page(items=_out(db, users), total=total)


@router.post(
    "/users",
    operation_id="adminCreateUser",
    summary="Create an account",
    status_code=201,
    responses=responses(401, 403, 409, 422),
)
def create_user(data: AdminUserInput, admin: Admin, db: Db) -> AdminUser:
    fields = data.model_dump(exclude={"password"})
    user = accounts.save(db, User(**fields, password_hash=hash_password(data.password.get_secret_value())))
    db.refresh(user)
    return _out(db, [user])[0]


@router.patch(
    "/users/{userId}",
    operation_id="adminUpdateUser",
    summary="Sponsor, disable or reset the password of an account",
    responses=responses(401, 403, 404, 409, 422),
)
def update_user(userId: uuid.UUID, data: AdminUserUpdate, admin: Admin, db: Db) -> AdminUser:
    user = _user(db, userId)
    changes = data.model_dump(exclude_unset=True, exclude={"password"})
    if changes.get("role") == "user" or changes.get("active") is False:
        accounts.keep_an_admin(db, user)
    for field, value in changes.items():
        setattr(user, field, value)
    if not user.active:
        cancel_all(db, user)
    elif not user.sponsored:
        cancel_all(db, user, paid_by="service")
    if data.password is not None:
        user.password_hash = hash_password(data.password.get_secret_value())
    if data.password is not None or not user.active:
        close_sessions(db, user)
    return _out(db, [accounts.save(db, user)])[0]


@router.delete(
    "/users/{userId}",
    operation_id="adminDeleteUser",
    summary="Delete an account and its content",
    status_code=204,
    responses=responses(401, 403, 404, 409, 422),
)
def delete_user(userId: uuid.UUID, admin: Admin, db: Db) -> None:
    user = _user(db, userId)
    accounts.delete(db, user)


def _settings(db: Db) -> ServiceSettingsOut:
    row, used = current_settings(db), total_usage(db)
    fields = {c.key: getattr(row, c.key) for c in row.__table__.columns if c.key != "id"}
    return ServiceSettingsOut(
        **fields,
        service_key_configured=bool(get_settings().service_key),
        spent_usd=used.spent,
        reserved_usd=used.reserved,
    )


@router.get(
    "/settings",
    operation_id="adminGetSettings",
    summary="Limits, budget and registration",
    responses=responses(401, 403),
)
def get_service_settings(admin: Admin, db: Db) -> ServiceSettingsOut:
    return _settings(db)


@router.patch(
    "/settings", operation_id="adminUpdateSettings", summary="Change them", responses=responses(401, 403, 422)
)
def update_service_settings(data: ServiceSettingsUpdate, admin: Admin, db: Db) -> ServiceSettingsOut:
    row = current_settings(db, lock=True)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(row, field, value)
    db.flush()
    return _settings(db)
