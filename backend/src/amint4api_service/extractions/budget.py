"""Money of the service (research.md, R4). Users with their own key have no budget here.

An extraction that waits or runs reserves its limit. When it ends, what counts is its cost.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from ..accounts.provider_keys import has_key
from ..models import Extraction, User
from ..settings import get_settings

ACTIVE = ("waiting", "running")


@dataclass(frozen=True)
class Usage:
    spent: float = 0.0
    reserved: float = 0.0


def _sums():
    active = Extraction.state.in_(ACTIVE)
    # The requests in progress when the limit is reached are paid: the cost can be more than what was reserved.
    reserved = func.greatest(Extraction.limit_usd, Extraction.cost_usd)
    return (
        func.coalesce(func.sum(case((active, 0), else_=Extraction.cost_usd)), 0),
        func.coalesce(func.sum(case((active, reserved), else_=0)), 0),
    )


def total_usage(db: Session) -> Usage:
    """Also of the accounts that were deleted."""
    return Usage(*map(float, db.execute(select(*_sums()).where(Extraction.paid_by == "service")).one()))


def usage_of(db: Session, users: list[User]) -> dict[uuid.UUID, Usage]:
    rows = db.execute(
        select(Extraction.user_id, *_sums())
        .where(Extraction.paid_by == "service", Extraction.user_id.in_([u.id for u in users]))
        .group_by(Extraction.user_id)
    )
    found = {user_id: Usage(float(spent), float(reserved)) for user_id, spent, reserved in rows}
    return {u.id: found.get(u.id, Usage()) for u in users}


def can_pay_with(db: Session, user: User) -> list[str]:
    own = ["own_key"] if has_key(db, user) else []
    return [*own, "service"] if user.sponsored and get_settings().service_key else own
