from app.core.config import (
    Settings,
    normalize_async_database_url,
    normalize_sync_database_url,
)


def test_normalize_async_database_url_handles_render_formats():
    assert (
        normalize_async_database_url("postgres://user:pass@host:5432/db")
        == "postgresql+asyncpg://user:pass@host:5432/db"
    )
    assert (
        normalize_async_database_url("postgresql://user:pass@host:5432/db?sslmode=require")
        == "postgresql+asyncpg://user:pass@host:5432/db?ssl=require"
    )


def test_normalize_sync_database_url_handles_asyncpg_and_ssl():
    assert (
        normalize_sync_database_url("postgresql+asyncpg://user:pass@host:5432/db?ssl=require")
        == "postgresql://user:pass@host:5432/db?sslmode=require"
    )


def test_cors_origins_accepts_csv_and_json():
    csv_settings = Settings(
        CORS_ORIGINS="https://nexus-ai.vercel.app/, http://localhost:5173/"  # type: ignore[arg-type]
    )
    assert csv_settings.CORS_ORIGINS == [
        "https://nexus-ai.vercel.app",
        "http://localhost:5173",
    ]

    json_settings = Settings(
        CORS_ORIGINS='["https://nexus-ai.vercel.app"]'  # type: ignore[arg-type]
    )
    assert json_settings.CORS_ORIGINS == ["https://nexus-ai.vercel.app"]
