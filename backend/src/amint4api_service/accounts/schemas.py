from typing import Annotated, Literal

from pydantic import AfterValidator, EmailStr, Field, SecretStr, StringConstraints

from ..schemas import Input, Schema


def _password(value: SecretStr) -> SecretStr:
    if not 10 <= len(value.get_secret_value()) <= 200:
        raise ValueError("it must have between 10 and 200 characters")
    return value


Username = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{3,30}$")]
Password = Annotated[SecretStr, AfterValidator(_password), Field(json_schema_extra={"writeOnly": True})]
# To check it, and not to set it: only a maximum, because a long one takes long to check.
GivenPassword = Annotated[SecretStr, Field(max_length=200, json_schema_extra={"writeOnly": True})]
PayWith = Literal["own_key", "service"]


class Registration(Input):
    username: Username
    email: EmailStr
    password: Password


class Credentials(Input):
    username: Annotated[str, StringConstraints(max_length=320)]
    password: GivenPassword


class MeUpdate(Input):
    email: EmailStr = None
    current_password: GivenPassword
    new_password: Password = None


class Budget(Schema):
    total_usd: float
    spent_usd: float
    reserved_usd: float
    available_usd: float


class Me(Schema):
    username: str
    email: str
    role: Literal["user", "admin"]
    can_extract_with: list[PayWith]
    budget: Budget | None
