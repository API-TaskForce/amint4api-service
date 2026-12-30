import datetime as dt
import uuid
from typing import Annotated, Literal

from pydantic import Field

from ..schemas import Input, Name, Schema, Visibility

Origin = Literal["generated", "uploaded", "reference"]
Description = Annotated[str, Field(max_length=2000)]
Icon = Literal["folder", "mail", "search", "weather", "map", "chat", "payment", "image", "audio", "code", "data", "ai"]


class DatasheetSummary(Schema):
    id: uuid.UUID
    name: str
    owner: str
    visibility: Visibility
    url: str | None
    origin: Origin
    latest_version: int
    currency: str | None
    plan_count: int
    endpoint_count: int
    conflict_count: int
    min_price: float | None
    max_price: float | None
    cost_usd: float | None
    icon: Icon | None
    updated_at: dt.datetime


class VersionSummary(Schema):
    number: int
    origin: Origin
    valid: bool
    incomplete: bool
    datasheet_date: dt.date | None
    cost_usd: float | None
    created_at: dt.datetime


class CollectionName(Schema):
    id: uuid.UUID
    name: str


class DatasheetOut(DatasheetSummary):
    versions: list[VersionSummary]
    collections: list[CollectionName]


class Evidence(Schema):
    url: str
    quote: str


class FactOut(Schema):
    code: str
    kind: str
    plan: str | None = None
    endpoint: str | None = None
    context: str | None = None
    metric: str | None = None
    values: list[dict]
    conflict: bool
    evidence: list[Evidence]


class ProducedBy(Schema):
    package: str
    base_version: str
    model: str


class VersionOut(VersionSummary):
    errors: list[str]
    warnings: list[str]
    conflicts: list[FactOut]
    evidence: dict[str, list[str]]
    produced_by: ProducedBy | None


class Upload(Input):
    yaml: str
    name: Name = None


class VersionUpload(Input):
    yaml: str


class DatasheetUpdate(Input):
    name: Name = None
    visibility: Visibility = None


class CollectionSummary(Schema):
    id: uuid.UUID
    name: str
    description: str | None
    owner: str
    visibility: Visibility
    icon: Icon
    datasheet_count: int
    datasheet_names: list[str]
    updated_at: dt.datetime


class CollectionOut(CollectionSummary):
    datasheets: list[DatasheetSummary]


class CollectionInput(Input):
    name: Name
    description: Description = None
    icon: Icon = "folder"
    visibility: Visibility = "private"


class CollectionUpdate(Input):
    name: Name = None
    description: Description = None
    icon: Icon = None
    visibility: Visibility = None


class Profile(Schema):
    username: str
    public_datasheets: int
    public_collections: int
    created_at: dt.datetime
