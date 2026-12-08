import json
from functools import lru_cache
from pathlib import Path
from typing import Annotated
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# Resolve project root (.env lives at NexusAI/.env)
ROOT_DIR = Path(__file__).resolve().parents[3]


def _rewrite_query_param(url: str, old_key: str, new_key: str) -> str:
    """Rename a query parameter in a database URL while preserving other params."""
    parts = urlsplit(url)
    if not parts.query:
        return url
    pairs = [
        (new_key if k == old_key else k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
    ]
    return urlunsplit(parts._replace(query=urlencode(pairs)))


def normalize_async_database_url(url: str) -> str:
    """Ensure PostgreSQL URLs use the asyncpg driver and asyncpg-compatible SSL params."""
    normalized = url.strip()
    if normalized.startswith("postgres://"):
        normalized = "postgresql+asyncpg://" + normalized.removeprefix("postgres://")
    elif normalized.startswith("postgresql://"):
        normalized = "postgresql+asyncpg://" + normalized.removeprefix("postgresql://")
    elif normalized.startswith("postgresql+psycopg://"):
        normalized = "postgresql+asyncpg://" + normalized.removeprefix("postgresql+psycopg://")

    if normalized.startswith("postgresql+asyncpg://"):
        normalized = _rewrite_query_param(normalized, "sslmode", "ssl")
    return normalized


def normalize_sync_database_url(url: str) -> str:
    """Convert SQLAlchemy PostgreSQL URLs into a standard psycopg DSN."""
    normalized = url.strip()
    if normalized.startswith("postgres://"):
        normalized = "postgresql://" + normalized.removeprefix("postgres://")
    elif normalized.startswith("postgresql+asyncpg://"):
        normalized = "postgresql://" + normalized.removeprefix("postgresql+asyncpg://")
    elif normalized.startswith("postgresql+psycopg://"):
        normalized = "postgresql://" + normalized.removeprefix("postgresql+psycopg://")

    if normalized.startswith("postgresql://"):
        normalized = _rewrite_query_param(normalized, "ssl", "sslmode")
    return normalized


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "NEXUS AI"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: Annotated[list[str], NoDecode] = ["http://localhost:5173"]

    # PostgreSQL connection string (Render's postgresql:// URLs are normalized automatically)
    DATABASE_URL: str = "postgresql+asyncpg://nexus:nexus_password@localhost:5432/nexus_ai"

    # Gemini API & ChromaDB settings
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    GEMINI_EMBEDDING_MODEL: str = "gemini-embedding-001"
    CHROMA_PERSIST_DIR: str = "./chroma_data"
    CHROMA_COLLECTION_NAME: str = "nexus_knowledge"

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> list[str]:
        """Accept either a JSON array string or a comma-separated list of origins."""
        if isinstance(value, list):
            return [str(item).strip().rstrip("/") for item in value if str(item).strip()]
        if isinstance(value, str):
            raw = value.strip()
            if not raw:
                return []
            if raw.startswith("["):
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    return [str(item).strip().rstrip("/") for item in parsed if str(item).strip()]
            return [item.strip().rstrip("/") for item in raw.split(",") if item.strip()]
        raise ValueError("CORS_ORIGINS must be a list or comma-separated string.")

    @property
    def async_database_url(self) -> str:
        """Return the async SQLAlchemy/Alembic connection URL."""
        return normalize_async_database_url(self.DATABASE_URL)

    @property
    def sync_database_url(self) -> str:
        """Return the standard psycopg DSN used by LangGraph's PostgresSaver."""
        return normalize_sync_database_url(self.DATABASE_URL)


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
