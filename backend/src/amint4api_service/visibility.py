"""Who can see what. Every query of Datasheets, versions, facts and collections uses these functions.

What a person cannot see answers 404, the same as what does not exist. Administrators have no privilege here:
they do not see the private content of others.
"""

import uuid

from sqlalchemy import ColumnElement, and_, or_, select
from sqlalchemy.orm import Session

from .errors import NotFound
from .models import Owned, User


def is_public[T: Owned](table: type[T]) -> ColumnElement[bool]:
    return and_(table.visibility == "public", table.hidden_at.is_(None), table.owner.has(User.active))


def visible[T: Owned](table: type[T], viewer: User | None) -> ColumnElement[bool]:
    """What is public, and what is theirs."""
    return or_(is_public(table), table.owner_id == viewer.id) if viewer else is_public(table)


def get_visible[T: Owned](db: Session, table: type[T], id: uuid.UUID, viewer: User | None) -> T:
    return _one(db, select(table).where(table.id == id, visible(table, viewer)))


def get_own[T: Owned](db: Session, table: type[T], id: uuid.UUID, user: User) -> T:
    """To change it. It is locked until the request ends."""
    return _one(db, select(table).where(table.id == id, table.owner_id == user.id).with_for_update())


def get_published[T: Owned](db: Session, table: type[T], id: uuid.UUID) -> T:
    """For the administrator, who can hide what its owner made public, or show it again."""
    return _one(db, select(table).where(table.id == id, table.visibility == "public").with_for_update())


def _one[T](db: Session, query) -> T:
    found = db.scalar(query)
    if found is None:
        raise NotFound
    return found
