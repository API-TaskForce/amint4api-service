"""Saves how an extraction ended: its Datasheet with its evidence, or its error."""

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import acm2yaml
from ..catalogue.service import next_number
from ..models import Datasheet, Extraction, Fact, Version

STAGES = {
    "S1": "discovery",
    "S2": "snapshot",
    "S3": "routing",
    "S4": "extraction",
    "S5": "merge",
    "S6": "generation",
}


def clean(value):
    """Pages can have null or broken characters, and PostgreSQL refuses them."""
    if isinstance(value, str):
        return value.replace("\x00", "\ufffd").encode("utf-8", "replace").decode()
    if isinstance(value, list):
        return [clean(v) for v in value]
    if isinstance(value, dict):
        return {clean(k): clean(v) for k, v in value.items()}
    return value


def failures(calls: list[dict], pages: list[dict]) -> list[dict]:
    def one(kind: str, item: dict) -> dict:
        stage = item.get("stage")
        return {
            "kind": kind,
            "stage": STAGES.get(stage, stage),
            "url": item.get("url"),
            "reason": str(item["reason"])[:500],
        }

    return clean([one("call", c) for c in calls] + [one("page", p) for p in pages])


def finish(
    row: Extraction,
    state: str,
    cost: float,
    code: str | None = None,
    message: str | None = None,
    failed: list[dict] = (),
    stage: str | None = None,
) -> None:
    """`stage`: where it was. None leaves the last one that was written."""
    row.stage = stage or row.stage
    row.state, row.finished_at = state, datetime.now(UTC)
    row.cost_usd = Decimal(str(cost))
    row.error_code = code
    if row.user_id is not None:  # of a deleted account only the money is kept
        row.error_message = clean(message)[:2000] if message else None
        row.failures = list(failed)


def _free_name(db: Session, row: Extraction) -> str:
    """The name that was asked, with a number if the user already has it."""
    taken = set(db.scalars(select(func.lower(Datasheet.name)).where(Datasheet.owner_id == row.user_id)))
    name, n = row.name, 1
    while name.lower() in taken:
        n += 1
        end = f" ({n})"
        name = row.name[: 200 - len(end)] + end
    return name


def save_result(db: Session, row: Extraction, result: dict) -> None:
    """A new Datasheet, private, or a new version of the one that was asked, which keeps its visibility."""
    failed = failures(result["failed_calls"], result["failed_pages"])
    finish(row, "completed", result["cost_usd"], failed=failed)
    row.stage = None
    if row.user_id is None:
        return
    now = datetime.now(UTC)
    # If the Datasheet was deleted while it was extracted, a new one is created: it is already paid.
    item = db.get(Datasheet, row.datasheet_id, with_for_update=True) if row.datasheet_id else None
    if item is None:
        item = Datasheet(owner_id=row.user_id, name=_free_name(db, row))
        db.add(item)
    item.url, item.updated_at = row.url, now
    db.flush()
    row.datasheet_id = item.id

    text = clean(result["datasheet"])
    parsed = acm2yaml.parse(text)  # its header, for the lists. The errors are those of the pipeline
    version = Version(
        datasheet_id=item.id,
        number=next_number(db, item),
        origin="generated",
        yaml=text,
        valid=result["valid"],
        incomplete=result["incomplete"],
        errors=clean(result["errors"]),
        warnings=clean(result["warnings"]),
        datasheet_date=parsed.date,
        currency=parsed.currency,
        plan_count=parsed.plan_count,
        produced_by={
            "package": result["package_version"],
            "base_version": result["base_version"],
            "model": result["model"],
        },
        extraction_id=row.id,
    )
    db.add(version)
    db.flush()
    db.add_all(
        Fact(
            version_id=version.id,
            code=f["id"],
            kind=f["kind"],
            conflict=bool(f["conflict"] or f.get("window_conflict")),
            data=clean(f),
        )
        for f in result["facts"]
    )
    db.flush()
