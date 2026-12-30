import uuid

from amint4api import InvalidInput
from amint4api.api import _api as check_input  # the same rules as the pipeline, whose version is fixed
from fastapi import APIRouter
from sqlalchemy import func, select

from ..catalogue.service import check_space
from ..db import Db
from ..errors import ApiError, responses
from ..models import Datasheet, Extraction
from ..schemas import Limit, Offset, Page
from ..security import CurrentUser
from ..service import current_settings
from ..visibility import get_own as get_own_content
from . import service
from .schemas import ExtractionOut, ExtractionRequest, State

router = APIRouter(prefix="/extractions", tags=["Extractions"])


@router.post(
    "",
    operation_id="createExtraction",
    summary="Ask for the Datasheet of an API",
    status_code=202,
    responses=responses(401, 402, 404, 409, 422),
)
def create_extraction(data: ExtractionRequest, user: CurrentUser, db: Db) -> ExtractionOut:
    """If the same extraction is already waiting or running, it is returned instead of a new one."""
    try:
        check_input(data.name, data.url, data.domains)
    except InvalidInput as exc:
        raise ApiError(422, "invalid_input", str(exc)) from None
    # One request at a time from here: for the budget, and for the same request sent twice.
    settings = current_settings(db, lock=True)
    item = service.the_same_in_progress(db, user, data.name, data.url)
    if item is None:
        if data.datasheet_id is not None:
            get_own_content(db, Datasheet, data.datasheet_id, user)
        else:
            check_space(db, user)
        paid_by = service.choose_who_pays(db, user, data.pay_with)
        if paid_by == "service":
            service.check_budget(db, user, settings)
        item = Extraction(
            user_id=user.id,
            **data.model_dump(exclude={"pay_with"}),
            paid_by=paid_by,
            limit_usd=settings.extraction_limit_usd,
        )
        db.add(item)
        db.flush()
        db.refresh(item)
    return service.out(db, [item])[0]


@router.get(
    "",
    operation_id="listExtractions",
    summary="Extractions of the account, the newest first",
    responses=responses(401, 422),
)
def list_extractions(
    user: CurrentUser, db: Db, state: State | None = None, limit: Limit = 20, offset: Offset = 0
) -> Page[ExtractionOut]:
    query = select(Extraction).where(Extraction.user_id == user.id)
    if state is not None:
        query = query.where(Extraction.state == state)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(query.order_by(Extraction.created_at.desc(), Extraction.id).limit(limit).offset(offset)).all()
    return Page(items=service.out(db, rows), total=total)


@router.get(
    "/{extractionId}",
    operation_id="getExtraction",
    summary="State, stage and cost",
    responses=responses(401, 404, 422),
)
def get_extraction(extractionId: uuid.UUID, user: CurrentUser, db: Db) -> ExtractionOut:
    return service.out(db, [service.get_own(db, extractionId, user)])[0]


@router.post(
    "/{extractionId}/cancel",
    operation_id="cancelExtraction",
    summary="Cancel it. Requests in progress are paid",
    status_code=202,
    responses=responses(401, 404, 409, 422),
)
def cancel_extraction(extractionId: uuid.UUID, user: CurrentUser, db: Db) -> ExtractionOut:
    return service.out(db, [service.cancel(db, extractionId, user)])[0]
