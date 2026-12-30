"""Base of the inputs and outputs. The API writes the names in camelCase."""

from typing import Annotated, Literal

from fastapi import Query
from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints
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


def one_line(value: str) -> str:
    if not value.isprintable():
        raise ValueError("it must be one line of text")
    return value


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200), AfterValidator(one_line)]
Visibility = Literal["private", "public"]
Order = Literal["updated", "name"]
Search = Annotated[str | None, Query(max_length=200, description="Part of a name, without accents or capitals")]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]
