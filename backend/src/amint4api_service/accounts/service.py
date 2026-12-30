"""Rules of the accounts, shared by their owners and the administrator."""

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..extractions.service import forget_user
from ..models import User
from ..service import current_settings


def save(db: Session, user: User) -> User:
    """Save a new or changed account. Names and emails are unique without capitals."""
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        for field in ("username", "email"):
            if f"uq_app_user_{field}" in str(exc.orig):
                raise ApiError(409, f"{field}_taken", f"That {field} is already in use.") from None
        raise
    return user


def by_login(db: Session, login: str) -> User | None:
    """By user name or email. A user name cannot have an @."""
    column = User.email if "@" in login else User.username
    return db.scalar(select(User).where(func.lower(column) == login.strip().lower()))


def keep_an_admin(db: Session, user: User) -> None:
    """Call it before an active administrator stops being one."""
    if user.role != "admin" or not user.active:
        return
    current_settings(db, lock=True)  # two administrators must not leave at the same time
    others = db.scalar(
        select(func.count()).select_from(User).where(User.role == "admin", User.active, User.id != user.id)
    )
    if not others:
        raise ApiError(409, "last_admin", "There must be at least one active administrator.")


def delete(db: Session, user: User) -> None:
    keep_an_admin(db, user)
    forget_user(db, user)
    db.delete(user)
