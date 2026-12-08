import asyncio
import logging
from contextlib import asynccontextmanager

import psycopg
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from langgraph.checkpoint.memory import MemorySaver

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.db.checkpointer import create_postgres_checkpointer
from app.db.session import engine

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(application: FastAPI):
    """Handle application startup, LangGraph checkpointer setup, and clean shutdown."""
    settings = get_settings()
    setup_logging(debug=settings.DEBUG)

    pool = None
    if settings.sync_database_url.startswith("postgresql://"):
        try:
            checkpointer, pool = await asyncio.to_thread(
                create_postgres_checkpointer,
                settings.sync_database_url,
            )
            application.state.checkpointer = checkpointer
            logger.info("Initialized LangGraph PostgreSQL checkpointer in 'langgraph' schema.")
        except (psycopg.Error, OSError) as exc:
            logger.warning(
                "Falling back to MemorySaver checkpointer (PostgreSQL unavailable): %s",
                exc,
            )
            application.state.checkpointer = MemorySaver()
    else:
        application.state.checkpointer = MemorySaver()

    try:
        yield
    finally:
        if pool is not None:
            await asyncio.to_thread(pool.close)
        await engine.dispose()


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application."""
    settings = get_settings()

    application = FastAPI(
        title=settings.APP_NAME,
        version="0.1.0",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(api_router, prefix=settings.API_V1_PREFIX)
    return application


app = create_app()
