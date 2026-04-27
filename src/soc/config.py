from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Database
    database_url: str = Field(default="sqlite:///./data/soc.db")

    # Anthropic
    anthropic_api_key: str = Field(default="")
    anthropic_model: str = Field(default="claude-sonnet-4-6")

    # Paths
    project_root: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[2])
    seed_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[2] / "seed")

    # Agent
    max_iterations_per_control: int = Field(default=4)
    max_tokens_per_control: int = Field(default=20_000)
    max_wall_clock_seconds_per_control: float = Field(default=120.0)

    # Logging
    log_level: str = Field(default="INFO")
    log_format: str = Field(default="console")  # "console" or "json"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def reset_settings_cache() -> None:
    """Clear the cached Settings instance. Tests use this when they need a
    fresh Settings reread (e.g., after monkeypatching DATABASE_URL)."""
    get_settings.cache_clear()
