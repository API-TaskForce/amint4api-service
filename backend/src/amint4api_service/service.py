"""State and versions of the service, and its settings."""

from importlib.metadata import version
from typing import Annotated, Literal

from amint4api.config import Settings as PipelineSettings
from fastapi import APIRouter, Response
from pydantic import Field
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from . import __version__
from .db import Db, new_session
from .models import ServiceSettings
from .schemas import Input, Schema

router = APIRouter(tags=["Service"])
MODEL = PipelineSettings().llm.model
Usd = Annotated[float, Field(ge=0, le=100_000, allow_inf_nan=False)]


class Health(Schema):
    status: Literal["ok", "degraded"]


class Info(Schema):
    service_version: str
    pipeline_version: str
    model: str
    registration_open: bool
    extraction_limit_usd: float


class ServiceSettingsOut(Schema):
    registration_open: bool
    total_budget_usd: float
    extraction_limit_usd: float
    extraction_max_minutes: int
    concurrent_extractions: int
    max_datasheets_per_user: int
    service_key_configured: bool
    spent_usd: float
    reserved_usd: float


class ServiceSettingsUpdate(Input):
    registration_open: bool = None
    total_budget_usd: Usd = None
    extraction_limit_usd: Annotated[Usd, Field(gt=0)] = None
    extraction_max_minutes: Annotated[int, Field(ge=1, le=1440)] = None
    concurrent_extractions: Annotated[int, Field(ge=1, le=20)] = None
    max_datasheets_per_user: Annotated[int, Field(ge=0, le=100_000)] = None


def current_settings(db: Session, lock: bool = False) -> ServiceSettings:
    return db.get_one(ServiceSettings, 1, with_for_update=lock)


@router.get(
    "/health",
    operation_id="getHealth",
    summary="State of the service",
    responses={503: {"description": "The database does not answer", "model": Health}},
)
def get_health(response: Response) -> Health:
    try:
        with new_session() as db:
            db.execute(text("select 1"))
    except SQLAlchemyError:
        response.status_code = 503
        return Health(status="degraded")
    return Health(status="ok")


@router.get("/info", operation_id="getInfo", summary="Versions, and whether registration is open")
def get_info(db: Db) -> Info:
    settings = current_settings(db)
    return Info(
        service_version=__version__,
        pipeline_version=version("amint4api"),
        model=MODEL,
        registration_open=settings.registration_open,
        extraction_limit_usd=float(settings.extraction_limit_usd),
    )
