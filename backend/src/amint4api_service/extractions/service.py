"""Rules of the extractions: who pays, turns, and cancellation. The worker runs them (worker.py)."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import Select, delete, func, or_, select, update
from sqlalchemy.orm import Session, aliased

from ..errors import ApiError, NotFound
from ..models import Extraction, ServiceSettings, User, Version
from .budget import ACTIVE, can_pay_with, total_usage, usage_of
from .schemas import ExtractionError, ExtractionOut


def choose_who_pays(db: Session, user: User, asked: str | None) -> str:
    options = can_pay_with(db, user)
    if asked is None and len(options) == 1:
        return options[0]
    if asked is None and options:
        raise ApiError(422, "choose_who_pays", "You can use your key or the one of the service. Send `payWith`.")
    if asked == "service" and asked not in options:
        raise ApiError(402, "not_sponsored", "Your account cannot use the key of the service. Use your own.")
    if asked not in options:
        raise ApiError(402, "no_provider_key", "To extract, add your Anthropic key in the settings.")
    return asked


def check_budget(db: Session, user: User, settings: ServiceSettings) -> None:
    """`settings` must be locked, so that two requests do not count the same money."""
    needed = float(settings.extraction_limit_usd)
    for whose, budget, used in (
        ("of your account", user.budget_usd, usage_of(db, [user])[user.id]),
        ("of the service", settings.total_budget_usd, total_usage(db)),
    ):
        left = max(0.0, float(budget) - used.spent - used.reserved)
        if left + 1e-9 < needed:
            raise ApiError(
                402,
                "budget_exceeded",
                f"The budget {whose} is not enough: an extraction needs {needed:.2f} USD and {left:.2f} are left. "
                "You can use your own key.",
            )


def turns() -> Select:
    """The ones that wait, with their place. Each user goes once before anybody goes twice, counting what they
    already have running: nobody fills the queue."""
    other = aliased(Extraction)
    running = (
        select(func.count())
        .where(other.user_id == Extraction.user_id, other.state == "running")
        .correlate(Extraction)
        .scalar_subquery()
    )
    own_order = func.row_number().over(partition_by=Extraction.user_id, order_by=(Extraction.created_at, Extraction.id))
    waiting = (
        select(Extraction.id, Extraction.created_at, (own_order + running).label("round"))
        .where(Extraction.state == "waiting")
        .subquery()
    )
    place = func.row_number().over(order_by=(waiting.c.round, waiting.c.created_at, waiting.c.id))
    return select(waiting.c.id, place.label("place"))


def out(db: Session, rows: list[Extraction]) -> list[ExtractionOut]:
    ids = [r.id for r in rows]
    places = {}
    if any(r.state == "waiting" for r in rows):
        ranked = turns().subquery()
        places = dict(db.execute(select(ranked.c.id, ranked.c.place).where(ranked.c.id.in_(ids))).all())
    versions = dict(
        db.execute(select(Version.extraction_id, Version.number).where(Version.extraction_id.in_(ids))).all()
    )
    return [
        ExtractionOut(
            **{k: getattr(r, k) for k in ExtractionOut.model_fields if k not in ("position", "error", "version")},
            position=places.get(r.id),
            version=versions.get(r.id),
            error=ExtractionError(code=r.error_code, message=r.error_message or "") if r.error_code else None,
        )
        for r in rows
    ]


def get_own(db: Session, id: uuid.UUID, user: User, lock: bool = False) -> Extraction:
    query = select(Extraction).where(Extraction.id == id, Extraction.user_id == user.id)
    found = db.scalar(query.with_for_update() if lock else query)
    if found is None:
        raise NotFound
    return found


def the_same_in_progress(db: Session, user: User, name: str, url: str) -> Extraction | None:
    return db.scalar(
        select(Extraction)
        .where(
            Extraction.user_id == user.id,
            func.lower(Extraction.name) == name.lower(),
            Extraction.url == url,
            Extraction.state.in_(ACTIVE),
            Extraction.cancel_requested_at.is_(None),
        )
        .order_by(Extraction.created_at)
        .limit(1)
    )


def _cancel(db: Session, condition) -> None:
    now = datetime.now(UTC)
    waiting = update(Extraction).where(condition, Extraction.state == "waiting")
    db.execute(waiting.values(state="cancelled", cancel_requested_at=now, finished_at=now))
    # The worker sees it in a moment. Until then it is still running, because it can still spend.
    running = update(Extraction).where(
        condition, Extraction.state == "running", Extraction.cancel_requested_at.is_(None)
    )
    db.execute(running.values(cancel_requested_at=now))


def cancel(db: Session, id: uuid.UUID, user: User) -> Extraction:
    item = get_own(db, id, user, lock=True)
    if item.state not in ACTIVE:
        raise ApiError(409, "already_finished", "The extraction has already finished.")
    _cancel(db, Extraction.id == item.id)
    db.refresh(item)
    return item


def cancel_all(db: Session, user: User, paid_by: str | None = None) -> None:
    """If the account is disabled, or stops being sponsored."""
    mine = Extraction.user_id == user.id
    _cancel(db, mine if paid_by is None else mine & (Extraction.paid_by == paid_by))


def forget_user(db: Session, user: User) -> None:
    """Before an account is deleted. What the service paid still counts, but nothing says whose it was."""
    cancel_all(db, user)
    mine = Extraction.user_id == user.id
    db.execute(delete(Extraction).where(mine, or_(Extraction.paid_by == "own_key", Extraction.started_at.is_(None))))
    db.execute(
        update(Extraction)
        .where(mine)
        .values(user_id=None, name="", url="", domains=None, error_message=None, failures=[])
    )
