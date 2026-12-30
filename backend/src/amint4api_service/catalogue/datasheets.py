"""Datasheets and their versions."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Path, Response

from .. import acm2yaml
from ..db import Db
from ..errors import ApiError, responses
from ..models import Datasheet, User
from ..schemas import Limit, Name, Offset, Order, Page, Search
from ..security import Caller, CurrentUser
from ..visibility import get_own, get_visible
from . import service
from .schemas import (
    DatasheetOut,
    DatasheetSummary,
    DatasheetUpdate,
    FactOut,
    Origin,
    Upload,
    VersionOut,
    VersionUpload,
)

router = APIRouter(prefix="/datasheets", tags=["Datasheets"])
Number = Annotated[int, Path(ge=1)]


@router.get("", operation_id="listDatasheets", summary="Explore and search Datasheets", responses=responses(401, 422))
def list_datasheets(
    viewer: Caller,
    db: Db,
    q: Search = None,
    owner: str | None = None,
    collection: uuid.UUID | None = None,
    origin: Origin | None = None,
    order: Order = "updated",
    limit: Limit = 20,
    offset: Offset = 0,
) -> Page[DatasheetSummary]:
    """Only what the caller can see: what is public, and what is theirs. `owner` with the own user name gives
    the own ones, private included."""
    query = service.datasheets(viewer)
    if q and q.strip():
        query = query.where(service.matches(q.strip(), Datasheet.name, User.username))
    if owner is not None:
        query = query.where(service.by_username(owner))
    if collection is not None:
        query = query.where(service.in_visible_collection(collection, viewer))
    if origin is not None:
        query = query.where(service.has_origin(origin))
    rows, total = service.page(db, query, Datasheet, order, limit, offset)
    return Page(items=[DatasheetSummary.model_validate(r) for r in rows], total=total)


@router.post(
    "",
    operation_id="uploadDatasheet",
    summary="Upload a Datasheet",
    status_code=201,
    responses=responses(401, 409, 413, 422),
)
def upload_datasheet(data: Upload, user: CurrentUser, db: Db) -> DatasheetOut:
    """It must be valid ACM2YAML 0.3. It is private until its owner publishes it."""
    service.check_space(db, user)
    parsed = acm2yaml.check(data.yaml)
    name = data.name or _default_name(parsed.name)
    item = service.save(db, Datasheet(owner_id=user.id, name=name, url=parsed.url))
    service.add_uploaded_version(db, item, data.yaml, parsed)
    return service.datasheet(db, item.id, user)


def _default_name(name: str) -> Name:
    name = " ".join(name.split())
    if len(name) > 200 or not name.isprintable():
        raise ApiError(422, "invalid_input", "`associated_saas` cannot be the name of the Datasheet. Send a `name`.")
    return name


@router.get(
    "/{datasheetId}",
    operation_id="getDatasheet",
    summary="A Datasheet and its versions",
    responses=responses(401, 404, 422),
)
def get_datasheet(datasheetId: uuid.UUID, viewer: Caller, db: Db) -> DatasheetOut:
    return service.datasheet(db, datasheetId, viewer)


@router.patch(
    "/{datasheetId}",
    operation_id="updateDatasheet",
    summary="Rename, publish or make private",
    responses=responses(401, 404, 409, 422),
)
def update_datasheet(datasheetId: uuid.UUID, data: DatasheetUpdate, user: CurrentUser, db: Db) -> DatasheetOut:
    item = get_own(db, Datasheet, datasheetId, user)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(item, field, value)
    service.save(db, item)
    return service.datasheet(db, item.id, user)


@router.delete(
    "/{datasheetId}",
    operation_id="deleteDatasheet",
    summary="Delete it with its versions",
    status_code=204,
    responses=responses(401, 404, 422),
)
def delete_datasheet(datasheetId: uuid.UUID, user: CurrentUser, db: Db) -> None:
    db.delete(get_own(db, Datasheet, datasheetId, user))


@router.post(
    "/{datasheetId}/versions",
    operation_id="uploadVersion",
    summary="Upload a new version",
    status_code=201,
    responses=responses(401, 404, 413, 422),
)
def upload_version(datasheetId: uuid.UUID, data: VersionUpload, user: CurrentUser, db: Db) -> VersionOut:
    item = get_own(db, Datasheet, datasheetId, user)
    parsed = acm2yaml.check(data.yaml)
    version = service.add_uploaded_version(db, item, data.yaml, parsed)
    item.url = parsed.url
    service.save(db, item)
    return service.version_out(db, version)


@router.get(
    "/{datasheetId}/versions/{number}",
    operation_id="getVersion",
    summary="A version, with its conflicts",
    responses=responses(401, 404, 422),
)
def get_version(datasheetId: uuid.UUID, number: Number, viewer: Caller, db: Db) -> VersionOut:
    return service.version_out(db, service.version(db, get_visible(db, Datasheet, datasheetId, viewer), number))


@router.get(
    "/{datasheetId}/versions/{number}/yaml",
    operation_id="downloadVersion",
    summary="The ACM2YAML text, as it was generated or uploaded",
    response_class=Response,
    responses={
        200: {"content": {"application/yaml": {"schema": {"type": "string"}}}},
        **responses(401, 404, 422),
    },
)
def download_version(datasheetId: uuid.UUID, number: Number, viewer: Caller, db: Db) -> Response:
    item = get_visible(db, Datasheet, datasheetId, viewer)
    return service.download(
        service.version(db, item, number).yaml.encode(),
        "application/yaml",
        f"{service.file_name(item.name)}-v{number}.yaml",
    )


@router.get(
    "/{datasheetId}/versions/{number}/facts",
    operation_id="listFacts",
    summary="Facts with the page and quote of each one",
    responses=responses(401, 404, 422),
)
def list_facts(datasheetId: uuid.UUID, number: Number, viewer: Caller, db: Db) -> list[FactOut]:
    return service.facts(db, service.version(db, get_visible(db, Datasheet, datasheetId, viewer), number))
