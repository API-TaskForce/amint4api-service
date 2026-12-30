import datetime as dt
import uuid
from typing import Annotated, Literal

from pydantic import Field

from ..schemas import Input, Name, Schema, Visibility

Origin = Literal["generated", "uploaded", "reference"]
Description = Annotated[str, Field(max_length=2000)]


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
    updated_at: dt.datetime


class VersionSummary(Schema):
    number: int
    origin: Origin
    valid: bool
    incomplete: bool
    datasheet_date: dt.date | None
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
    datasheet_count: int
    updated_at: dt.datetime


class CollectionOut(CollectionSummary):
    datasheets: list[DatasheetSummary]


class CollectionInput(Input):
    name: Name
    description: Description = None
    visibility: Visibility = "private"


class CollectionUpdate(Input):
    name: Name = None
    description: Description = None
    visibility: Visibility = None


class Profile(Schema):
    username: str
    public_datasheets: int
    public_collections: int
    created_at: dt.datetime
