from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import MemorySaver
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import get_db
from app.rag.vector_store import ChromaVectorStore, VectorStore
from app.services.gemini_client import GeminiClient, LLMClient, LLMConfigurationError

_FALLBACK_CHECKPOINTER = MemorySaver()


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency that yields an async SQLAlchemy session."""
    async for session in get_db():
        yield session


def get_gemini_client() -> GeminiClient:
    """Build the configured GeminiClient or raise 503 if the API key is unset."""
    settings = get_settings()
    try:
        return GeminiClient(
            api_key=settings.GEMINI_API_KEY,
            model=settings.GEMINI_MODEL,
            embedding_model=settings.GEMINI_EMBEDDING_MODEL,
        )
    except LLMConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc


def get_llm_client() -> LLMClient:
    """FastAPI dependency providing the configured Gemini LLM client."""
    return get_gemini_client()


def get_vector_store() -> VectorStore:
    """FastAPI dependency providing the persistent ChromaDB vector store."""
    settings = get_settings()
    embedder = get_gemini_client()
    return ChromaVectorStore(
        persist_dir=settings.CHROMA_PERSIST_DIR,
        collection_name=settings.CHROMA_COLLECTION_NAME,
        embedder=embedder,
    )


def get_checkpointer(request: Request) -> BaseCheckpointSaver:
    """Return the app-level LangGraph checkpointer (PostgreSQL or fallback MemorySaver)."""
    checkpointer = getattr(request.app.state, "checkpointer", None)
    return checkpointer or _FALLBACK_CHECKPOINTER


DbSession = Annotated[AsyncSession, Depends(get_db_session)]
LLMDep = Annotated[LLMClient, Depends(get_llm_client)]
VectorStoreDep = Annotated[VectorStore, Depends(get_vector_store)]
CheckpointerDep = Annotated[BaseCheckpointSaver, Depends(get_checkpointer)]
