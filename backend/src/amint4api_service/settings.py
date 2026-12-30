"""Configuration, from environment variables that start with A4A_."""

import base64
import binascii
import tempfile
from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="A4A_", extra="ignore")

    database_url: str = "postgresql+psycopg://amint4api:amint4api@localhost:15432/amint4api"
    # 32 random bytes in base64: it encrypts the provider keys of the users.
    secret_key: SecretStr
    # The session cookie only travels by https. False only for http://localhost.
    cookie_secure: bool = True
    session_days: int = 30
    # Other addresses of the frontend, if it is not served from the same one. Separated by commas.
    allowed_origins: str = ""

    # Key of Anthropic of the service, for the sponsored accounts. Empty: each user needs their own.
    service_anthropic_key: SecretStr = SecretStr("")
    # Files of the extractions in progress, and of the ones that failed in the last days.
    work_dir: Path = Path(tempfile.gettempdir()) / "amint4api-service"

    @field_validator("secret_key")
    @classmethod
    def _is_a_key(cls, value: SecretStr) -> SecretStr:
        try:
            valid = len(base64.b64decode(value.get_secret_value(), validate=True)) == 32
        except (binascii.Error, ValueError):
            valid = False
        if not valid:
            raise ValueError("A4A_SECRET_KEY must be 32 bytes in base64")
        return value

    @property
    def service_key(self) -> str:
        return self.service_anthropic_key.get_secret_value().strip()

    @property
    def origins(self) -> set[str]:
        return {o.strip().rstrip("/") for o in self.allowed_origins.split(",") if o.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
