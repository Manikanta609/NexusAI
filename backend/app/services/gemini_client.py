import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Protocol, TypeVar

from google import genai
from google.genai import errors, types
from pydantic import BaseModel

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)
R = TypeVar("R")
TRANSIENT_STATUS_CODES = {429, 500, 503, 504}


class LLMConfigurationError(RuntimeError):
    """Raised when the Gemini API key is missing or invalidly configured."""


class LLMClient(Protocol):
    """Minimal interface for LLM calls so LangGraph nodes stay easy to test."""

    async def generate_text(self, system_prompt: str, user_prompt: str) -> str:
        """Generate a plain-text or markdown response."""
        ...

    async def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: type[T],
    ) -> T:
        """Generate a structured response validated against a Pydantic schema."""
        ...


class EmbeddingClient(Protocol):
    """Minimal interface for text embeddings so RAG components stay easy to test."""

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of text strings into float vectors."""
        ...


class GeminiClient:
    """Async wrapper around the Google GenAI SDK for text, JSON, and embeddings."""

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-3.5-flash-lite",
        embedding_model: str = "gemini-embedding-001",
        max_retries: int = 3,
    ) -> None:
        if not api_key or api_key == "your_gemini_api_key_here":
            raise LLMConfigurationError(
                "GEMINI_API_KEY is not configured. Set a valid key in .env."
            )
        self._client = genai.Client(api_key=api_key)
        self._model = model
        self._embedding_model = embedding_model
        self._max_retries = max_retries

    async def _with_retry(self, operation: Callable[[], Awaitable[R]]) -> R:
        """Execute an async Gemini SDK call with exponential backoff on 429/5xx."""
        for attempt in range(self._max_retries + 1):
            try:
                return await operation()
            except errors.APIError as exc:
                is_transient = exc.code in TRANSIENT_STATUS_CODES
                if not is_transient or attempt == self._max_retries:
                    raise
                delay = 2**attempt
                logger.warning(
                    "Transient Gemini error (code=%s); retrying in %ss (attempt %s/%s)",
                    exc.code,
                    delay,
                    attempt + 1,
                    self._max_retries,
                )
                await asyncio.sleep(delay)
        raise RuntimeError("Unreachable retry state")

    async def generate_text(self, system_prompt: str, user_prompt: str) -> str:
        """Generate a text response from Gemini."""
        response = await self._with_retry(
            lambda: self._client.aio.models.generate_content(
                model=self._model,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=0.3,
                ),
            )
        )
        return (response.text or "").strip()

    async def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: type[T],
    ) -> T:
        """Generate structured JSON from Gemini and validate it with Pydantic."""
        response = await self._with_retry(
            lambda: self._client.aio.models.generate_content(
                model=self._model,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=0.2,
                    response_mime_type="application/json",
                    response_schema=schema,
                ),
            )
        )
        raw_text = (response.text or "").strip()
        return schema.model_validate_json(raw_text)

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Generate embedding vectors for a list of text chunks."""
        if not texts:
            return []
        response = await self._with_retry(
            lambda: self._client.aio.models.embed_content(
                model=self._embedding_model,
                contents=texts,
            )
        )
        return [list(item.values or []) for item in (response.embeddings or [])]
