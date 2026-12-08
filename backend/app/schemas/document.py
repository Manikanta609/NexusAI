import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DocumentCreate(BaseModel):
    """Metadata payload for registering a document record."""

    filename: str = Field(..., max_length=255)
    content_type: str = Field(..., max_length=128)
    session_id: uuid.UUID | None = None


class DocumentRead(BaseModel):
    """Serialized representation of a tracked document."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID | None = None
    filename: str
    content_type: str
    status: str
    chunk_count: int
    chroma_collection: str
    error_message: str | None = None
    created_at: datetime
