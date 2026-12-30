"""What the administrator can do with the content of the catalogue."""

import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Path

from ..catalogue import service
from ..catalogue.schemas import VersionOut
from ..db import Db
from ..errors import ApiError, responses
from ..models import Collection, Datasheet, Owned
from ..schemas import Input
from ..security import Admin
from ..visibility import get_own, get_published

router = APIRouter(prefix="/admin", tags=["Administration"])


class Moderation(Input):
    hidden: bool


class ReferenceMark(Input):
    reference: bool


def _hide(item: Owned, hidden: bool) -> None:
    item.hidden_at = (item.hidden_at or datetime.now(UTC)) if hidden else None


@router.patch(
    "/datasheets/{datasheetId}",
    operation_id="adminModerateDatasheet",
    summary="Hide a public Datasheet, or show it again",
    status_code=204,
    responses=responses(401, 403, 404, 422),
)
def moderate_datasheet(datasheetId: uuid.UUID, data: Moderation, admin: Admin, db: Db) -> None:
    _hide(get_published(db, Datasheet, datasheetId), data.hidden)


@router.patch(
    "/collections/{collectionId}",
    operation_id="adminModerateCollection",
    summary="Hide a public collection, or show it again",
    status_code=204,
    responses=responses(401, 403, 404, 422),
)
def moderate_collection(collectionId: uuid.UUID, data: Moderation, admin: Admin, db: Db) -> None:
    _hide(get_published(db, Collection, collectionId), data.hidden)


@router.patch(
    "/datasheets/{datasheetId}/versions/{number}",
    operation_id="adminMarkReference",
    summary="Mark an uploaded version of the own catalogue as reference, or not",
    responses=responses(401, 403, 404, 409, 422),
)
def mark_reference(
    datasheetId: uuid.UUID, number: Annotated[int, Path(ge=1)], data: ReferenceMark, admin: Admin, db: Db
) -> VersionOut:
    version = service.version(db, get_own(db, Datasheet, datasheetId, admin), number)
    if version.origin == "generated":
        raise ApiError(409, "generated_version", "A generated version cannot be a reference.")
    version.origin = "reference" if data.reference else "uploaded"
    db.flush()
    return service.version_out(db, version)
