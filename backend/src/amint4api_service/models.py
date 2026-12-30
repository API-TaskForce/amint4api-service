"""Tables. See data-model.md of specification 002."""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, MetaData, Numeric, String, func, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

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
