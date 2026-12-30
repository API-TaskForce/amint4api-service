"""Base of the inputs and outputs. The API writes the names in camelCase."""

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class Schema(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)


class Input(Schema):
    """An unknown field is an error, and not something silently ignored."""

    model_config = ConfigDict(extra="forbid")


class Problem(Schema):
    type: str
    title: str
    status: int
    code: str
    detail: str | None = None
    errors: list[str] | None = None


class Page[T](Schema):
    items: list[T]
    total: int
