"""Tables. See data-model.md of specification 002."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    LargeBinary,
    MetaData,
    Numeric,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

Usd = Numeric(12, 6)


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_N_name)s",
            "pk": "pk_%(table_name)s",
        }
    )
    type_annotation_map = {datetime: DateTime(timezone=True), Decimal: Usd}


class Row(Base):
    __abstract__ = True
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class User(Row):
    __tablename__ = "app_user"  # `user` is a reserved word of SQL
    __table_args__ = (
        Index("uq_app_user_username", func.lower(text("username")), unique=True),
        Index("uq_app_user_email", func.lower(text("email")), unique=True),
        CheckConstraint("role in ('user', 'admin')", name="role"),
        CheckConstraint("budget_usd >= 0", name="budget"),
    )
    username: Mapped[str] = mapped_column(String(30))
    email: Mapped[str] = mapped_column(String(320))
    password_hash: Mapped[str]
    role: Mapped[str] = mapped_column(default="user")
    active: Mapped[bool] = mapped_column(default=True)
    sponsored: Mapped[bool] = mapped_column(default=False)
    budget_usd: Mapped[Decimal] = mapped_column(default=Decimal(0))


class UserSession(Row):
    __tablename__ = "user_session"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("app_user.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(unique=True)
    last_used_at: Mapped[datetime] = mapped_column(server_default=func.now())
    expires_at: Mapped[datetime]


class AccessKey(Row):
    """For a client service that acts as the user. Revoking it deletes it."""

    __tablename__ = "access_key"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("app_user.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    token_hash: Mapped[str] = mapped_column(unique=True)
    last4: Mapped[str] = mapped_column(String(4))
    last_used_at: Mapped[datetime | None]


class LoginAttempt(Row):
    """Failed log ins and registrations, to slow down who repeats them."""

    __tablename__ = "login_attempt"
    __table_args__ = (Index("ix_login_attempt_key_created_at", "key", "created_at"),)
    key: Mapped[str]


class ServiceSettings(Base):
    __tablename__ = "service_settings"
    __table_args__ = (CheckConstraint("id = 1", name="one_row"),)
    id: Mapped[int] = mapped_column(primary_key=True, default=1)
    registration_open: Mapped[bool] = mapped_column(server_default=text("true"))
    total_budget_usd: Mapped[Decimal] = mapped_column(server_default=text("0"))
    extraction_limit_usd: Mapped[Decimal] = mapped_column(server_default=text("1.5"))
    extraction_max_minutes: Mapped[int] = mapped_column(server_default=text("45"))
    concurrent_extractions: Mapped[int] = mapped_column(server_default=text("1"))
    max_datasheets_per_user: Mapped[int] = mapped_column(server_default=text("200"))


class Owned(Row):
    """What a user has in their profile. Who can see it is decided in visibility.py, and only there."""

    __abstract__ = True
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("app_user.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(200))
    visibility: Mapped[str] = mapped_column(default="private")
    hidden_at: Mapped[datetime | None]  # by the administrator
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Datasheet(Owned):
    __tablename__ = "datasheet"
    __table_args__ = (
        Index("uq_datasheet_owner_id_name", "owner_id", func.lower(text("name")), unique=True),
        CheckConstraint("visibility in ('private', 'public')", name="visibility"),
    )
    url: Mapped[str | None]
    owner: Mapped[User] = relationship()


class Version(Row):
    __tablename__ = "version"
    __table_args__ = (
        UniqueConstraint("datasheet_id", "number"),
        CheckConstraint("origin in ('generated', 'uploaded', 'reference')", name="origin"),
        CheckConstraint("number > 0", name="number"),
    )
    datasheet_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("datasheet.id", ondelete="CASCADE"))
    number: Mapped[int]
    origin: Mapped[str]
    yaml: Mapped[str]
    valid: Mapped[bool] = mapped_column(default=True)
    incomplete: Mapped[bool] = mapped_column(default=False)
    errors: Mapped[list[str]] = mapped_column(JSONB, default=list)
    warnings: Mapped[list[str]] = mapped_column(JSONB, default=list)
    datasheet_date: Mapped[date | None]
    currency: Mapped[str | None]
    plan_count: Mapped[int] = mapped_column(default=0)
    produced_by: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))  # package, base_version and model
    # For the lists. Null in the versions saved before 0.2.0, until `migrate` calculates them.
    endpoint_count: Mapped[int | None]
    conflict_count: Mapped[int | None]
    min_price: Mapped[float | None]
    max_price: Mapped[float | None]
    # What making it costs, with its search of pages. Null if it is not known, or if it was not extracted.
    cost_usd: Mapped[Decimal | None]
    # Facts of each value. Only if the text does not have them (see store.py): if not, they are read from it.
    evidence: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    extraction_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("extraction.id", ondelete="SET NULL"), unique=True
    )


class Fact(Row):
    __tablename__ = "fact"
    __table_args__ = (UniqueConstraint("version_id", "code"),)
    version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("version.id", ondelete="CASCADE"))
    code: Mapped[str]
    kind: Mapped[str]
    conflict: Mapped[bool]
    data: Mapped[dict] = mapped_column(JSONB)  # as the pipeline gives it, with its evidence


class Collection(Owned):
    __tablename__ = "collection"
    __table_args__ = (
        Index("uq_collection_owner_id_name", "owner_id", func.lower(text("name")), unique=True),
        CheckConstraint("visibility in ('private', 'public')", name="visibility"),
    )
    description: Mapped[str | None]
    icon: Mapped[str] = mapped_column(server_default="folder")
    owner: Mapped[User] = relationship()


class CollectionDatasheet(Base):
    """A Datasheet can be in several collections: it is the same one, and not a copy."""

    __tablename__ = "collection_datasheet"
    collection_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("collection.id", ondelete="CASCADE"), primary_key=True)
    datasheet_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("datasheet.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    added_at: Mapped[datetime] = mapped_column(server_default=func.now())


class ProviderKey(Row):
    """Key of the model provider of a user. Encrypted: see encryption.py."""

    __tablename__ = "provider_key"
    __table_args__ = (UniqueConstraint("user_id", "provider"),)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("app_user.id", ondelete="CASCADE"))
    provider: Mapped[str]
    ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    last4: Mapped[str] = mapped_column(String(4))
    checked_at: Mapped[datetime]


class Extraction(Row):
    __tablename__ = "extraction"
    __table_args__ = (
        CheckConstraint(
            "state in ('waiting', 'running', 'completed', 'failed', 'cancelled', 'interrupted')", name="state"
        ),
        CheckConstraint("paid_by in ('own_key', 'service')", name="paid_by"),
        Index("ix_extraction_state_created_at", "state", "created_at"),
    )
    # Without user if the account was deleted: the money that the service paid still counts.
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("app_user.id", ondelete="SET NULL"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    url: Mapped[str]
    domains: Mapped[list[str] | None] = mapped_column(JSONB(none_as_null=True))
    datasheet_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("datasheet.id", ondelete="SET NULL"), index=True)
    paid_by: Mapped[str]
    limit_usd: Mapped[Decimal]
    cost_usd: Mapped[Decimal] = mapped_column(default=Decimal(0))
    state: Mapped[str] = mapped_column(default="waiting")
    stage: Mapped[str | None]
    activity: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))  # only while it runs: see activity.py
    error_code: Mapped[str | None]
    error_message: Mapped[str | None]
    failures: Mapped[list[dict]] = mapped_column(JSONB, default=list)
    cancel_requested_at: Mapped[datetime | None]
    started_at: Mapped[datetime | None]
    heartbeat_at: Mapped[datetime | None]
    finished_at: Mapped[datetime | None]
