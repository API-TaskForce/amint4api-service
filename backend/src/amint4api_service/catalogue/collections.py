"""Collections of Datasheets."""

import uuid

from fastapi import APIRouter, Response
from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert

from ..db import Db
from ..errors import NotFound, responses
from ..models import Collection, CollectionDatasheet, Datasheet, User
from ..schemas import Limit, Offset, Order, Page, Search
from ..security import Caller, CurrentUser
from ..visibility import get_own, get_visible
from . import service
from .schemas import CollectionInput, CollectionOut, CollectionSummary, CollectionUpdate

router = APIRouter(prefix="/collections", tags=["Collections"])


@router.get("", operation_id="listCollections", summary="Explore and search collections", responses=responses(401, 422))
def list_collections(
    viewer: Caller,
    db: Db,
    q: Search = None,
    owner: str | None = None,
    order: Order = "updated",
    limit: Limit = 20,
    offset: Offset = 0,
) -> Page[CollectionSummary]:
    """Only what the caller can see: what is public, and what is theirs."""
    query = service.collections(viewer)
    if q and q.strip():
        query = query.where(service.matches(q.strip(), Collection.name, User.username))
    if owner is not None:
        query = query.where(service.by_username(owner))
    rows, total = service.page(db, query, Collection, order, limit, offset)
    return Page(items=[CollectionSummary.model_validate(r) for r in rows], total=total)


@router.post(
    "",
    operation_id="createCollection",
    summary="Create a collection",
    status_code=201,
    responses=responses(401, 409, 422),
)
def create_collection(data: CollectionInput, user: CurrentUser, db: Db) -> CollectionOut:
    item = Collection(
        owner_id=user.id,
        name=data.name,
        description=data.description or None,
        icon=data.icon,
        visibility=data.visibility,
    )
    return service.collection(db, service.save(db, item).id, user)


@router.get(
    "/{collectionId}",
    operation_id="getCollection",
    summary="A collection and its Datasheets",
    responses=responses(401, 404, 422),
)
def get_collection(collectionId: uuid.UUID, viewer: Caller, db: Db) -> CollectionOut:
    """Others see only the public Datasheets in it, and nothing says that there are more."""
    return service.collection(db, collectionId, viewer)


@router.patch(
    "/{collectionId}",
    operation_id="updateCollection",
    summary="Rename, describe, publish or make private",
    responses=responses(401, 404, 409, 422),
)
def update_collection(collectionId: uuid.UUID, data: CollectionUpdate, user: CurrentUser, db: Db) -> CollectionOut:
    item = get_own(db, Collection, collectionId, user)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(item, field, value or None)
    service.save(db, item)
    return service.collection(db, item.id, user)


@router.delete(
    "/{collectionId}",
    operation_id="deleteCollection",
    summary="Delete it. Its Datasheets stay",
    status_code=204,
    responses=responses(401, 404, 422),
)
def delete_collection(collectionId: uuid.UUID, user: CurrentUser, db: Db) -> None:
    db.delete(get_own(db, Collection, collectionId, user))


@router.put(
    "/{collectionId}/datasheets/{datasheetId}",
    operation_id="addToCollection",
    summary="Add an own Datasheet",
    status_code=204,
    responses=responses(401, 404, 422),
)
def add_to_collection(collectionId: uuid.UUID, datasheetId: uuid.UUID, user: CurrentUser, db: Db) -> None:
    collection = get_own(db, Collection, collectionId, user)
    datasheet = get_own(db, Datasheet, datasheetId, user)
    added = db.execute(
        insert(CollectionDatasheet)
        .values(collection_id=collection.id, datasheet_id=datasheet.id)
        .on_conflict_do_nothing()
    )
    if added.rowcount:  # it could be there already
        service.save(db, collection)


@router.delete(
    "/{collectionId}/datasheets/{datasheetId}",
    operation_id="removeFromCollection",
    summary="Take a Datasheet out. It is not deleted",
    status_code=204,
    responses=responses(401, 404, 422),
)
def remove_from_collection(collectionId: uuid.UUID, datasheetId: uuid.UUID, user: CurrentUser, db: Db) -> None:
    collection = get_own(db, Collection, collectionId, user)
    removed = db.execute(
        delete(CollectionDatasheet).where(
            CollectionDatasheet.collection_id == collection.id, CollectionDatasheet.datasheet_id == datasheetId
        )
    )
    if not removed.rowcount:
        raise NotFound
    service.save(db, collection)


@router.get(
    "/{collectionId}/download",
    operation_id="downloadCollection",
    summary="The last version of its Datasheets, in a ZIP",
    response_class=Response,
    responses={
        200: {"content": {"application/zip": {"schema": {"type": "string", "format": "binary"}}}},
        **responses(401, 404, 422),
    },
)
def download_collection(collectionId: uuid.UUID, viewer: Caller, db: Db) -> Response:
    item = get_visible(db, Collection, collectionId, viewer)
    return service.download(
        service.zip_of(db, item.id, viewer), "application/zip", f"{service.file_name(item.name)}.zip"
    )
