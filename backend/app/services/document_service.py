import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document
from app.models.research_session import ResearchSession
from app.rag.chunker import chunk_text
from app.rag.loader import extract_text_from_bytes
from app.rag.vector_store import VectorStore


class DocumentNotFoundError(LookupError):
    """Raised when a document ID does not exist."""


class SessionNotFoundError(LookupError):
    """Raised when a referenced research session ID does not exist."""


class DocumentService:
    """Coordinates document parsing, ChromaDB indexing, and PostgreSQL metadata."""

    def __init__(
        self,
        db: AsyncSession,
        vector_store: VectorStore | None,
        collection_name: str,
    ) -> None:
        self.db = db
        self.vector_store = vector_store
        self.collection_name = collection_name

    async def upload_and_index(
        self,
        filename: str,
        content_type: str,
        raw_bytes: bytes,
        session_id: uuid.UUID | None = None,
    ) -> Document:
        """Extract text, chunk it, store vectors in ChromaDB, and persist metadata."""
        if session_id is not None:
            result = await self.db.execute(
                select(ResearchSession.id).where(ResearchSession.id == session_id)
            )
            if result.scalar_one_or_none() is None:
                raise SessionNotFoundError(f"Research session '{session_id}' not found.")

        # Validate & parse before creating the DB row so invalid files fail cleanly
        text = extract_text_from_bytes(filename, raw_bytes)
        chunks = chunk_text(text)

        document = Document(
            id=uuid.uuid4(),
            session_id=session_id,
            filename=filename,
            content_type=content_type or "application/octet-stream",
            status="indexing",
            chunk_count=0,
            chroma_collection=self.collection_name,
        )
        self.db.add(document)
        await self.db.commit()
        await self.db.refresh(document)

        if self.vector_store is None:
            raise RuntimeError("Vector store is required to index documents.")

        try:
            count = await self.vector_store.upsert_document(
                document_id=document.id,
                filename=filename,
                chunks=chunks,
                session_id=session_id,
            )
            document.chunk_count = count
            document.status = "ready"
            await self.db.commit()
            await self.db.refresh(document)
        except Exception as exc:
            document.status = "failed"
            document.error_message = str(exc)
            await self.db.commit()
            await self.db.refresh(document)
            raise

        return document

    async def list_documents(
        self,
        session_id: uuid.UUID | None = None,
    ) -> list[Document]:
        """List documents (optionally filtered to a session), newest first."""
        stmt = select(Document).order_by(Document.created_at.desc())
        if session_id is not None:
            stmt = stmt.where(Document.session_id == session_id)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def delete_document(self, document_id: uuid.UUID) -> None:
        """Remove a document's vectors from ChromaDB and its record from PostgreSQL."""
        result = await self.db.execute(select(Document).where(Document.id == document_id))
        document = result.scalar_one_or_none()
        if document is None:
            raise DocumentNotFoundError(f"Document '{document_id}' not found.")

        if self.vector_store is not None:
            await self.vector_store.delete_document(document_id)
        await self.db.delete(document)
        await self.db.commit()
