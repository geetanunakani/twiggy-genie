"""Settings loaded from environment variables (and backend/.env if present)."""
import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, SecretStr, field_validator

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
ALLOWED_DATABASE = "twiggy_genie"


class Settings(BaseModel):
    mongodb_uri: SecretStr = SecretStr("")
    database_name: str = ALLOWED_DATABASE
    gemini_api_key: SecretStr = SecretStr("")
    jwt_secret: SecretStr = SecretStr("")
    environment: str = "development"
    mcp_allowed_hosts: str = ""  # comma-separated public hostnames for /mcp

    @field_validator("database_name")
    @classmethod
    def only_own_database(cls, value: str) -> str:
        # Stops a typo from pointing this app at another project's data.
        if value != ALLOWED_DATABASE:
            raise ValueError(f"DATABASE_NAME must be '{ALLOWED_DATABASE}'")
        return value


@lru_cache
def get_settings() -> Settings:
    load_dotenv(ENV_FILE)  # real environment variables take priority
    values = {name: os.getenv(name.upper()) for name in Settings.model_fields}
    return Settings(**{k: v for k, v in values.items() if v})
