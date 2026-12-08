import asyncio
import uuid
from dataclasses import dataclass
from typing import Any, Protocol

import chromadb

from app.rag.chunker import DocumentChunk
from app.services.gemini_client import EmbeddingClient


@dataclass(frozen=True)
class RetrievedChunk:
    """A retrieved document passage with provenance metadata."""

    document_id: str
    filename: str
    chunk_index: int
    text: str
    distance: float | None = None


class VectorStore(Protocol):
    """Interface for vector storage and semantic search."""

    async def upsert_document(
        self,
        document_id: uuid.UUID,
        filename: str,
        chunks: list[DocumentChunk],
        session_id: uuid.UUID | None = None,
    ) -> int:
        """Embed and store all chunks for a document; returns chunk count."""
        ...

    async def query(
        self,
        query_text: str,
        top_k: int = 4,
        session_id: uuid.UUID | None = None,
    ) -> list[RetrievedChunk]:
        """Return top-k semantically similar chunks (global + optional session)."""
        ...

    async def delete_document(self, document_id: uuid.UUID) -> None:
        """Delete all stored chunks belonging to `document_id`."""
        ...


class ChromaVectorStore:
    """ChromaDB-backed vector store using Gemini embeddings."""

    def __init__(
        self,
        persist_dir: str,
        collection_name: str,
        embedder: EmbeddingClient,
        client: Any | None = None,
    ) -> None:
        self._embedder = embedder
        self._client = client or chromadb.PersistentClient(path=persist_dir)
        self._collection = self._client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    async def upsert_document(
        self,
        document_id: uuid.UUID,
        filename: str,
        chunks: list[DocumentChunk],
        session_id: uuid.UUID | None = None,
    ) -> int:
        """Embed chunks with Gemini and upsert them into ChromaDB."""
        if not chunks:
            return 0

        texts = [chunk.text for chunk in chunks]
        embeddings = await self._embedder.embed_texts(texts)
        if len(embeddings) != len(chunks):
            raise RuntimeError(f"Expected {len(chunks)} embeddings, received {len(embeddings)}.")

        doc_id_str = str(document_id)
        session_str = str(session_id) if session_id else ""
        ids = [f"{doc_id_str}:{chunk.index}" for chunk in chunks]
        metadatas = [
            {
                "document_id": doc_id_str,
                "filename": filename,
                "chunk_index": chunk.index,
                "session_id": session_str,
            }
            for chunk in chunks
        ]

        await asyncio.to_thread(
            self._collection.upsert,
            ids=ids,
            embeddings=embeddings,
            documents=texts,
            metadatas=metadatas,
        )
        return len(chunks)

    async def query(
        self,
        query_text: str,
        top_k: int = 4,
        session_id: uuid.UUID | None = None,
    ) -> list[RetrievedChunk]:
        """Search ChromaDB for the most relevant chunks."""
        total_items = await asyncio.to_thread(self._collection.count)
        if total_items == 0:
            return []

        query_vectors = await self._embedder.embed_texts([query_text])
        if not query_vectors:
            return []

        where_filter: dict[str, Any] = (
            {"session_id": {"$in": ["", str(session_id)]}} if session_id else {"session_id": ""}
        )

        # Chroma raises if n_results > matching items; cap by total_items safely
        n_results = min(top_k, total_items)
        results = await asyncio.to_thread(
            self._collection.query,
            query_embeddings=[query_vectors[0]],
            n_results=n_results,
            where=where_filter,
        )

        docs = (results.get("documents") or [[]])[0]
        metas = (results.get("metadatas") or [[]])[0]
        distances = (results.get("distances") or [[]])[0]

        retrieved: list[RetrievedChunk] = []
        for idx, text in enumerate(docs):
            meta = metas[idx] if idx < len(metas) and metas[idx] else {}
            dist = distances[idx] if idx < len(distances) else None
            retrieved.append(
                RetrievedChunk(
                    document_id=str(meta.get("document_id", "")),
                    filename=str(meta.get("filename", "unknown")),
                    chunk_index=int(meta.get("chunk_index", 0)),
                    text=text,
                    distance=float(dist) if dist is not None else None,
                )
            )
        return retrieved

    async def delete_document(self, document_id: uuid.UUID) -> None:
        """Remove all chunks associated with `document_id` from ChromaDB."""
        await asyncio.to_thread(
            self._collection.delete,
            where={"document_id": str(document_id)},
        )
