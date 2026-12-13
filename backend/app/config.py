import json
from functools import lru_cache
from typing import Annotated, List

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Vehicle Tracking Backend"
    environment: str = "development"
    debug: bool = False

    database_url: str = "sqlite:///./vehicle_tracking.db"
    ingest_api_key: str = "change-me"
    # NoDecode: let our validator read the raw text from .env (a,b,c) itself
    cors_origins: Annotated[List[str], NoDecode] = ["http://localhost:3000"]
    snapshot_freshness_seconds: int = 60
    max_future_skew_seconds: int = 300
    status_check_interval_seconds: int = 5   # how often camera status changes are checked (0 = off)
    log_level: str = "INFO"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @field_validator("cors_origins", mode="before")
    @classmethod
    def split_origins(cls, value):
        # Accept  a,b,c   or   ["a","b","c"]   in .env
        if isinstance(value, str):
            value = value.strip()
            if value.startswith("["):
                return json.loads(value)
            return [item.strip() for item in value.split(",") if item.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()