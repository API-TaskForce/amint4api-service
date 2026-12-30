"""Model providers, and the key of each user."""

import re
from datetime import UTC, datetime
from typing import Annotated

import anthropic
from fastapi import APIRouter
from pydantic import Field, SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import Db
from ..encryption import decrypt, encrypt
from ..errors import ApiError, NotFound, responses
from ..models import ProviderKey, User
from ..schemas import Input, Schema
from ..security import CurrentUser, SessionUser, check_attempts, record_attempt
from ..service import MODEL

router = APIRouter()
ANTHROPIC = "anthropic"


class Provider(Schema):
    id: str
    name: str
    available: bool
    models: list[str]


class ProviderKeyOut(Schema):
    provider: str
    last4: str
    checked_at: datetime


class ProviderKeyInput(Input):
    key: Annotated[SecretStr, Field(max_length=500, json_schema_extra={"writeOnly": True})]


# The pipeline only works with one model. The others are shown as coming soon.
PROVIDERS = [
    Provider(id=ANTHROPIC, name="Anthropic", available=True, models=[MODEL]),
    Provider(id="openai", name="OpenAI", available=False, models=[]),
    Provider(id="google", name="Google", available=False, models=[]),
]


def _owner(user_id, provider: str) -> str:
    return f"{user_id}:{provider}"


def _find(db: Session, user_id, provider: str = ANTHROPIC) -> ProviderKey | None:
    return db.scalar(select(ProviderKey).where(ProviderKey.user_id == user_id, ProviderKey.provider == provider))


def has_key(db: Session, user: User) -> bool:
    return _find(db, user.id) is not None


def read_key(db: Session, user_id) -> str | None:
    """Only for the worker, when an extraction starts."""
    row = _find(db, user_id)
    return decrypt(row.ciphertext, _owner(user_id, row.provider)) if row else None


def check_key(key: str) -> None:
    """Asks the provider for the model, which is free."""
    wrong = ApiError(422, "invalid_provider_key", "Anthropic does not accept this key.")
    if not re.fullmatch(r"[A-Za-z0-9_-]{20,500}", key):
        raise wrong
    try:
        anthropic.Anthropic(api_key=key, timeout=15, max_retries=1).models.retrieve(MODEL)
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError, anthropic.NotFoundError):
        raise wrong from None
    except anthropic.APIError:
        raise ApiError(503, "provider_unavailable", "Anthropic does not answer. The key was not saved.") from None


@router.get(
    "/providers",
    operation_id="listProviders",
    summary="Model providers. The ones not available are coming soon",
    tags=["Service"],
)
def list_providers() -> list[Provider]:
    return PROVIDERS


@router.get(
    "/me/provider-keys",
    operation_id="listProviderKeys",
    summary="Keys of the model providers, without the key",
    tags=["Settings"],
    responses=responses(401),
)
def list_provider_keys(user: CurrentUser, db: Db) -> list[ProviderKeyOut]:
    rows = db.scalars(select(ProviderKey).where(ProviderKey.user_id == user.id).order_by(ProviderKey.provider))
    return [ProviderKeyOut.model_validate(r) for r in rows]


@router.put(
    "/me/provider-keys/{provider}",
    operation_id="saveProviderKey",
    summary="Check and save a key, or replace it",
    tags=["Settings"],
    responses=responses(401, 403, 404, 422, 429, 503),
)
def save_provider_key(provider: str, data: ProviderKeyInput, user: SessionUser, db: Db) -> ProviderKeyOut:
    if provider not in {p.id for p in PROVIDERS if p.available}:
        raise NotFound
    attempts = f"provider-key:{user.id}"
    check_attempts(db, {attempts: 20})  # nobody must use the service to try stolen keys
    record_attempt(db, attempts)
    key = data.key.get_secret_value().strip()
    check_key(key)
    row = _find(db, user.id, provider) or ProviderKey(user_id=user.id, provider=provider)
    row.ciphertext, row.last4 = encrypt(key, _owner(user.id, provider)), key[-4:]
    row.checked_at = datetime.now(UTC)
    db.add(row)
    db.flush()
    return ProviderKeyOut.model_validate(row)


@router.delete(
    "/me/provider-keys/{provider}",
    operation_id="deleteProviderKey",
    summary="Delete a key",
    tags=["Settings"],
    status_code=204,
    responses=responses(401, 403, 404, 422),
)
def delete_provider_key(provider: str, user: SessionUser, db: Db) -> None:
    row = _find(db, user.id, provider)
    if row is None:
        raise NotFound
    db.delete(row)
