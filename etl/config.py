"""Typed access to environment settings and the version-controlled business rules."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
QUARANTINE_DIR = ROOT / "data" / "quarantine"
METADATA_DIR = ROOT / "data" / "metadata"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5544
    postgres_db: str = "fundlens"
    postgres_user: str = "fundlens_owner"
    postgres_password: str = ""
    analytics_db_user: str = "fundlens_reader"
    analytics_db_password: str = ""
    bi_db_user: str = "fundlens_bi"
    bi_db_password: str = ""
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-5-5"
    api_auth_token: str = ""
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    def url(self, *, reader: bool = False, database: str | None = None) -> URL:
        """Owner URL for ETL and migrations; reader URL for the API and the assistant."""
        return URL.create(
            "postgresql+psycopg",
            username=self.analytics_db_user if reader else self.postgres_user,
            password=self.analytics_db_password if reader else self.postgres_password,
            host=self.postgres_host,
            port=self.postgres_port,
            database=database or self.postgres_db,
        )


settings = Settings()


@lru_cache
def rules() -> dict[str, Any]:
    return yaml.safe_load((ROOT / "config" / "business_rules.yaml").read_text("utf-8"))
