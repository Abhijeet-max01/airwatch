"""Centralized configuration and YAML pipeline settings loader for AirWatch."""

import os
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

import yaml
from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


def _resolve_repo_root() -> Path:
    env_root = os.getenv("AIRWATCH_ROOT")
    if env_root:
        p = Path(env_root)
        if (p / "data_platform" / "config" / "sources.yaml").exists():
            return p
    for base in [Path(__file__).resolve(), Path.cwd().resolve(), Path("/app")]:
        for parent in [base, *base.parents]:
            if (parent / "data_platform" / "config" / "sources.yaml").exists():
                return parent
    return Path(__file__).resolve().parents[3]


REPO_ROOT = _resolve_repo_root()
DATA_PLATFORM_DIR = REPO_ROOT / "data_platform"
CONFIG_YAML_PATH = DATA_PLATFORM_DIR / "config" / "sources.yaml"
ARTIFACTS_DIR = DATA_PLATFORM_DIR / "artifacts"
DBT_PROJECT_DIR = REPO_ROOT / "warehouse_dbt"


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables and `.env`."""

    model_config = SettingsConfigDict(
        env_file=str(REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str | None = Field(default=None, validation_alias="DATABASE_URL")
    supabase_db_url: str | None = Field(default=None, validation_alias="SUPABASE_DB_URL")

    openaq_api_key: str | None = Field(default=None, validation_alias="OPENAQ_API_KEY")
    openweather_api_key: str | None = Field(default=None, validation_alias="OPENWEATHER_API_KEY")
    nasa_firms_map_key: str | None = Field(default=None, validation_alias="NASA_FIRMS_MAP_KEY")

    gemini_api_key: str | None = Field(default=None, validation_alias="GEMINI_API_KEY")
    gemini_model: str = Field(default="gemini-2.5-flash", validation_alias="GEMINI_MODEL")
    openai_api_key: str | None = Field(default=None, validation_alias="OPENAI_API_KEY")
    openai_base_url: str = Field(
        default="https://api.openai.com/v1", validation_alias="OPENAI_BASE_URL"
    )
    openai_model: str = Field(default="gpt-4o-mini", validation_alias="OPENAI_MODEL")

    api_host: str = Field(default="0.0.0.0", validation_alias="API_HOST")
    api_port: int = Field(default=8000, validation_alias="API_PORT")
    cors_origins: str = Field(
        default="http://localhost:3000,http://127.0.0.1:3000",
        validation_alias="CORS_ORIGINS",
    )
    airwatch_admin_key: str = Field(
        default="dev-admin-key-change-me", validation_alias="AIRWATCH_ADMIN_KEY"
    )
    environment: str = Field(default="development", validation_alias="ENVIRONMENT")

    @computed_field  # type: ignore[prop-decorator]
    @property
    def resolved_database_url(self) -> str:
        """Return DATABASE_URL or fallback SUPABASE_DB_URL if configured."""
        url = self.database_url or self.supabase_db_url
        if not url:
            raise ValueError(
                "No database URL configured. Set DATABASE_URL or SUPABASE_DB_URL in .env."
            )
        return url

    @property
    def has_database_url(self) -> bool:
        return bool(self.database_url or self.supabase_db_url)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def dbt_env_vars(self) -> dict[str, str]:
        """Extract DBT_* environment variables from the resolved PostgreSQL URL."""
        parsed = urlparse(self.resolved_database_url)
        return {
            "DBT_HOST": parsed.hostname or "localhost",
            "DBT_PORT": str(parsed.port or 5432),
            "DBT_USER": unquote(parsed.username or "postgres"),
            "DBT_PASSWORD": unquote(parsed.password or ""),
            "DBT_DBNAME": (parsed.path or "/postgres").lstrip("/") or "postgres",
        }


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


@lru_cache(maxsize=1)
def get_pipeline_config() -> dict[str, Any]:
    """Load pipeline, quality, ML, and city configuration from `sources.yaml`."""
    return yaml.safe_load(CONFIG_YAML_PATH.read_text(encoding="utf-8"))
