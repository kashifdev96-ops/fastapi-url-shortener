"""Application configuration loaded from environment variables / ``.env``."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings sourced from environment variables or a ``.env`` file.

    Attributes:
        database_url: SQLAlchemy connection URL for the persistence layer.
        base_url: Public base URL used to construct returned short links.
        rate_limit_per_minute: Maximum shorten requests allowed per client IP
            per minute (token-bucket capacity / refill rate).
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "sqlite:///./shortener.db"
    base_url: str = "http://localhost:8000"
    rate_limit_per_minute: int = 60


@lru_cache
def get_settings() -> Settings:
    """Return a cached :class:`Settings` instance.

    Caching avoids re-reading the environment on every request while still
    allowing tests to clear the cache (``get_settings.cache_clear()``).
    """

    return Settings()
