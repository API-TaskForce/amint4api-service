"""Access keys, for the client services that act as the user (US5)."""

import secrets
import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter
from pydantic import AfterValidator, StringConstraints
from sqlalchemy import select

from ..db import Db
from ..errors import NotFound, responses
from ..models import AccessKey
from ..schemas import Input, Schema, one_line
from ..security import CurrentUser, SessionUser, fingerprint

router = APIRouter(prefix="/me/access-keys", tags=["Settings"])
PREFIX = "a4a_"  # so that who finds one knows what it is


class AccessKeyInput(Input):
    name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100), AfterValidator(one_line)
    ]


class AccessKeyOut(Schema):
    id: uuid.UUID
    name: str
    last4: str
    created_at: datetime
    last_used_at: datetime | None


class NewAccessKey(AccessKeyOut):
    key: str


@router.get("", operation_id="listAccessKeys", summary="Access keys for client services", responses=responses(401))
def list_access_keys(user: CurrentUser, db: Db) -> list[AccessKeyOut]:
    rows = db.scalars(select(AccessKey).where(AccessKey.user_id == user.id).order_by(AccessKey.created_at))
    return [AccessKeyOut.model_validate(r) for r in rows]


@router.post(
    "",
    operation_id="createAccessKey",
    summary="Create an access key. It is shown only now",
    status_code=201,
    responses=responses(401, 403, 422),
)
def create_access_key(data: AccessKeyInput, user: SessionUser, db: Db) -> NewAccessKey:
    key = PREFIX + secrets.token_urlsafe(32)
    row = AccessKey(user_id=user.id, name=data.name, token_hash=fingerprint(key), last4=key[-4:])
    db.add(row)
    db.flush()
    db.refresh(row)
    return NewAccessKey(**AccessKeyOut.model_validate(row).model_dump(), key=key)


@router.delete(
    "/{accessKeyId}",
    operation_id="revokeAccessKey",
    summary="Revoke an access key",
    status_code=204,
    responses=responses(401, 403, 404, 422),
)
def revoke_access_key(accessKeyId: uuid.UUID, user: SessionUser, db: Db) -> None:
    row = db.scalar(select(AccessKey).where(AccessKey.id == accessKeyId, AccessKey.user_id == user.id))
    if row is None:
        raise NotFound
    db.delete(row)
