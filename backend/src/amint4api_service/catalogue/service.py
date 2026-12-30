"""Queries and rules of the catalogue. Who sees what comes from visibility.py."""

import io
import re
import unicodedata
import uuid
import zipfile
from datetime import UTC, datetime

from fastapi import Response
from sqlalchemy import ARRAY, ColumnElement, Select, String, and_, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased

from .. import acm2yaml
from ..errors import ApiError, NotFound
from ..models import Collection, CollectionDatasheet, Datasheet, Fact, Owned, User, Version
from ..service import current_settings
from ..visibility import visible
from .schemas import (
    CollectionName,
    CollectionOut,
    CollectionSummary,
    DatasheetOut,
    DatasheetSummary,
    FactOut,
    VersionOut,
    VersionSummary,
)

# ---------------------------------------------------------------- common


def save[T: Owned](db: Session, item: T) -> T:
    item.updated_at = datetime.now(UTC)
    db.add(item)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        if f"uq_{item.__tablename__}_owner_id_name" in str(exc.orig):
            raise ApiError(409, "name_taken", f"You already have a {item.__tablename__} with that name.") from None
        raise
    return item


def matches(text: str, *columns) -> ColumnElement[bool]:
    """Any of the columns has the text in it, without accents or capitals."""

    def plain(value):
        return func.unaccent(func.lower(value))

    return or_(*(func.strpos(plain(c), plain(text)) > 0 for c in columns))


def by_username(name: str) -> ColumnElement[bool]:
    return func.lower(User.username) == name.strip().lower()


def page(db: Session, query: Select, table: type[Owned], order: str, limit: int, offset: int) -> tuple[list, int]:
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    first = func.lower(table.name) if order == "name" else table.updated_at.desc()
    return db.execute(query.order_by(first, table.id).limit(limit).offset(offset)).all(), total


def file_name(name: str) -> str:
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")[:80] or "datasheet"


def download(content: bytes, kind: str, name: str) -> Response:
    headers = {"Content-Disposition": f'attachment; filename="{name}"', "X-Content-Type-Options": "nosniff"}
    return Response(content, media_type=kind, headers=headers)


# ---------------------------------------------------------------- Datasheets


def _latest() -> ColumnElement[bool]:
    other = aliased(Version)
    number = select(func.max(other.number)).where(other.datasheet_id == Datasheet.id)
    return and_(Version.datasheet_id == Datasheet.id, Version.number == number.correlate(Datasheet).scalar_subquery())


def datasheets(viewer: User | None) -> Select:
    """The ones the viewer can see, as rows for `summary`. The text of the Datasheet is not read."""
    # The icon of the first collection it was put in. The folder says nothing of an API.
    icon = (
        select(Collection.icon)
        .join(CollectionDatasheet, CollectionDatasheet.collection_id == Collection.id)
        .where(CollectionDatasheet.datasheet_id == Datasheet.id, visible(Collection, viewer))
        .where(Collection.icon != "folder")
        .order_by(CollectionDatasheet.added_at, Collection.id)
        .limit(1)
        .correlate(Datasheet)
        .scalar_subquery()
    )
    return (
        select(
            Datasheet.id,
            Datasheet.name,
            User.username.label("owner"),
            Datasheet.visibility,
            Datasheet.url,
            Version.origin,
            Version.number.label("latest_version"),
            Version.currency,
            Version.plan_count,
            func.coalesce(Version.endpoint_count, 0).label("endpoint_count"),
            func.coalesce(Version.conflict_count, 0).label("conflict_count"),
            Version.min_price,
            Version.max_price,
            Version.cost_usd,
            icon.label("icon"),
            Datasheet.updated_at,
        )
        .join(User, User.id == Datasheet.owner_id)
        .join(Version, _latest())
        .where(visible(Datasheet, viewer))
    )


def in_collection(collection_id: uuid.UUID) -> ColumnElement[bool]:
    return Datasheet.id.in_(
        select(CollectionDatasheet.datasheet_id).where(CollectionDatasheet.collection_id == collection_id)
    )


def in_visible_collection(id: uuid.UUID, viewer: User | None) -> ColumnElement[bool]:
    return and_(
        in_collection(id), select(Collection.id).where(Collection.id == id, visible(Collection, viewer)).exists()
    )


def has_origin(origin: str) -> ColumnElement[bool]:
    return Version.origin == origin  # of the last version, which is the one in the list


def datasheet(db: Session, id: uuid.UUID, viewer: User | None) -> DatasheetOut:
    row = db.execute(datasheets(viewer).where(Datasheet.id == id)).one_or_none()
    if row is None:
        raise NotFound
    columns = [getattr(Version, name) for name in VersionSummary.model_fields]
    versions = db.execute(select(*columns).where(Version.datasheet_id == id).order_by(Version.number.desc()))
    collections = db.execute(
        select(Collection.id, Collection.name)
        .join(CollectionDatasheet, CollectionDatasheet.collection_id == Collection.id)
        .where(CollectionDatasheet.datasheet_id == id, visible(Collection, viewer))
        .order_by(func.lower(Collection.name))
    )
    return DatasheetOut(
        **row._mapping,
        versions=[VersionSummary.model_validate(v) for v in versions],
        collections=[CollectionName.model_validate(c) for c in collections],
    )


def numbers(parsed: acm2yaml.Parsed) -> dict:
    """What the lists show of a version."""
    names = ("plan_count", "endpoint_count", "conflict_count", "min_price", "max_price")
    return {name: getattr(parsed, name) for name in names}


def complete_old_versions(db: Session) -> None:
    """The ones saved before the lists showed these numbers."""
    for item in db.scalars(select(Version).where(Version.endpoint_count.is_(None))):
        for name, value in numbers(acm2yaml.parse(item.yaml)).items():
            setattr(item, name, value)


def check_space(db: Session, user: User) -> None:
    """Registration can be open, and nobody must fill the disk."""
    limit = current_settings(db).max_datasheets_per_user
    if db.scalar(select(func.count()).where(Datasheet.owner_id == user.id)) >= limit:
        raise ApiError(409, "too_many_datasheets", f"An account can keep {limit} Datasheets. Delete one first.")


def free_name(db: Session, owner_id: uuid.UUID, wanted: str) -> str:
    """The name that is wanted, with a number if the user already has it."""
    taken = set(db.scalars(select(func.lower(Datasheet.name)).where(Datasheet.owner_id == owner_id)))
    name, n = wanted, 1
    while name.lower() in taken:
        n += 1
        end = f" ({n})"
        name = wanted[: 200 - len(end)] + end
    return name


def next_number(db: Session, item: Datasheet) -> int:
    """`item` must be locked or new, so that two versions do not take the same number."""
    return (db.scalar(select(func.max(Version.number)).where(Version.datasheet_id == item.id)) or 0) + 1


def add_uploaded_version(db: Session, item: Datasheet, text: str, parsed: acm2yaml.Parsed) -> Version:
    version = Version(
        datasheet_id=item.id,
        number=next_number(db, item),
        origin="uploaded",
        yaml=text,
        warnings=parsed.warnings,
        datasheet_date=parsed.date,
        currency=parsed.currency,
        **numbers(parsed),
    )
    db.add(version)
    db.flush()
    return version


# ---------------------------------------------------------------- versions


def version(db: Session, item: Datasheet, number: int) -> Version:
    """`item` comes from visibility.py: a version is seen by who sees its Datasheet."""
    found = db.scalar(select(Version).where(Version.datasheet_id == item.id, Version.number == number))
    if found is None:
        raise NotFound
    return found


def facts(db: Session, item: Version, only_conflicts: bool = False) -> list[FactOut]:
    query = select(Fact).where(Fact.version_id == item.id).order_by(func.length(Fact.code), Fact.code)
    if only_conflicts:
        query = query.where(Fact.conflict)
    return [
        FactOut(
            code=f.code,
            kind=f.kind,
            conflict=f.conflict,
            **{k: f.data.get(k) for k in ("plan", "endpoint", "context", "metric")},
            values=f.data.get("values") or [],
            evidence=f.data.get("evidence") or [],
        )
        for f in db.scalars(query)
    ]


def version_out(db: Session, item: Version) -> VersionOut:
    return VersionOut(
        **VersionSummary.model_validate(item).model_dump(),
        errors=item.errors,
        warnings=item.warnings,
        conflicts=facts(db, item, only_conflicts=True),
        evidence=(item.evidence or acm2yaml.evidence(item.yaml)) if item.origin == "generated" else {},
        produced_by=item.produced_by,
    )


# ---------------------------------------------------------------- collections


def collections(viewer: User | None) -> Select:
    """The ones the viewer can see. The count is of the Datasheets that they can see."""
    inside = (
        select()
        .select_from(CollectionDatasheet)
        .join(Datasheet, Datasheet.id == CollectionDatasheet.datasheet_id)
        .where(CollectionDatasheet.collection_id == Collection.id, visible(Datasheet, viewer))
        .correlate(Collection)
    )
    count = inside.add_columns(func.count()).scalar_subquery()
    names = inside.add_columns(Datasheet.name).order_by(func.lower(Datasheet.name)).limit(4).scalar_subquery()
    return (
        select(
            Collection.id,
            Collection.name,
            Collection.description,
            User.username.label("owner"),
            Collection.visibility,
            Collection.icon,
            count.label("datasheet_count"),
            func.array(names, type_=ARRAY(String)).label("datasheet_names"),
            Collection.updated_at,
        )
        .join(User, User.id == Collection.owner_id)
        .where(visible(Collection, viewer))
    )


def collection(db: Session, id: uuid.UUID, viewer: User | None) -> CollectionOut:
    row = db.execute(collections(viewer).where(Collection.id == id)).one_or_none()
    if row is None:
        raise NotFound
    inside = db.execute(datasheets(viewer).where(in_collection(id)).order_by(func.lower(Datasheet.name)))
    return CollectionOut(
        **CollectionSummary.model_validate(row).model_dump(),
        datasheets=[DatasheetSummary.model_validate(d) for d in inside],
    )


def zip_of(db: Session, id: uuid.UUID, viewer: User | None) -> bytes:
    """The last version of the Datasheets that the viewer can see in it."""
    query = (
        select(Datasheet.name, Version.yaml)
        .join(Version, _latest())
        .where(in_collection(id), visible(Datasheet, viewer))
        .order_by(func.lower(Datasheet.name))
        .execution_options(yield_per=20)
    )
    file, used = io.BytesIO(), set()
    with zipfile.ZipFile(file, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, text in db.execute(query):
            base = unique = file_name(name)
            n = 1
            while unique in used:  # different names can give the same file
                n += 1
                unique = f"{base}-{n}"
            used.add(unique)
            archive.writestr(f"{unique}.yaml", text.encode())
    return file.getvalue()
