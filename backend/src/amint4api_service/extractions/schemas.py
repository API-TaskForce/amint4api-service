import datetime as dt
import uuid
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from ..accounts.schemas import PayWith
from ..schemas import Input, Name, Schema

State = Literal["waiting", "running", "completed", "failed", "cancelled", "interrupted"]
Stage = Literal["discovery", "snapshot", "routing", "extraction", "merge", "generation"]
ErrorCode = Literal["no_sources", "provider_error", "invalid_credential", "limit_reached", "timeout", "internal"]


class ExtractionRequest(Input):
    name: Name
    url: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
    domains: Annotated[list[Annotated[str, Field(max_length=253)]], Field(min_length=1, max_length=20)] = None
    datasheet_id: uuid.UUID = None
    pay_with: PayWith = None


class ExtractionError(Schema):
    code: ErrorCode
    message: str


class Failure(Schema):
    kind: Literal["call", "page"]
    stage: str | None
    url: str | None
    reason: str


class ActivityOut(Schema):
    action: Literal[
        "search_plans",
        "search_limits",
        "search_endpoints",
        "explore_site",
        "read_page",
        "open_page",
        "choose_page",
        "find_prices",
        "find_quotas",
        "find_rates",
        "find_endpoints",
        "join_facts",
        "write_datasheet",
        "correct_datasheet",
    ]
    url: str | None
    done: int
    total: int | None
    facts: int | None


class ExtractionOut(Schema):
    id: uuid.UUID
    name: str
    url: str
    state: State
    stage: Stage | None
    activity: ActivityOut | None
    position: int | None
    paid_by: PayWith
    cost_usd: float
    limit_usd: float
    error: ExtractionError | None
    failures: list[Failure]
    datasheet_id: uuid.UUID | None
    version: int | None
    created_at: dt.datetime
    started_at: dt.datetime | None
    finished_at: dt.datetime | None
