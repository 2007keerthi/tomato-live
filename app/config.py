
"""Read settings from the environment. Exit if a required one is missing or too weak."""

import sys

from pydantic import Field, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Values the process needs before it can serve requests."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    redis_url: str
    jwt_secret: str = Field(min_length=32)
    port: int = 8000
    eval_enabled: bool = False
    payment_webhook_secret: str


def load_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as exc:
        names = ", ".join(str(error["loc"][0]) for error in exc.errors())
        print(f"Invalid or missing settings: {names}", file=sys.stderr)
        raise SystemExit(1) from None


settings = load_settings()
