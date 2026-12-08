import uuid
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status

from app.api.deps import DbSession, VectorStoreDep
from app.core.config import get_settings
from app.rag.loader import UnsupportedDocumentTypeError
from app.schemas.document import DocumentRead
from app.services.document_service import (
    DocumentNotFoundError,
    DocumentService,
    SessionNotFoundError,
)

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("", response_model=DocumentRead, status_code=status.HTTP_201_CREATED)
async def upload_document(
    db: DbSession,
    vector_store: VectorStoreDep,
    file: Annotated[UploadFile, File(...)],
    session_id: Annotated[uuid.UUID | None, Form()] = None,
) -> DocumentRead:
    """Upload a PDF, Markdown, or TXT file and index it into ChromaDB."""
    settings = get_settings()
    raw_bytes = await file.read()
    service = DocumentService(
        db=db,
        vector_store=vector_store,
        collection_name=settings.CHROMA_COLLECTION_NAME,
    )
    try:
        doc = await service.upload_and_index(
            filename=file.filename or "untitled.txt",
            content_type=file.content_type or "application/octet-stream",
            raw_bytes=raw_bytes,
            session_id=session_id,
        )
    except UnsupportedDocumentTypeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except SessionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return DocumentRead.model_validate(doc)


@router.get("", response_model=list[DocumentRead])
async def list_documents(
    db: DbSession,
    session_id: uuid.UUID | None = None,
) -> list[DocumentRead]:
    """List indexed documents stored in PostgreSQL."""
    settings = get_settings()
    service = DocumentService(
        db=db,
        vector_store=None,
        collection_name=settings.CHROMA_COLLECTION_NAME,
    )
    docs = await service.list_documents(session_id=session_id)
    return [DocumentRead.model_validate(doc) for doc in docs]


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: uuid.UUID,
    db: DbSession,
    vector_store: VectorStoreDep,
) -> None:
    """Delete a document from both ChromaDB and PostgreSQL."""
    settings = get_settings()
    service = DocumentService(
        db=db,
        vector_store=vector_store,
        collection_name=settings.CHROMA_COLLECTION_NAME,
    )
    try:
        await service.delete_document(document_id)
    except DocumentNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
