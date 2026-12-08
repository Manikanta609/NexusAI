import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class MessageCreate(BaseModel):
    """Request body for adding a message or agent trace step to a session."""

    role: str = Field(..., max_length=32, examples=["user", "assistant", "agent_step"])
    content: str = Field(..., min_length=1)
    agent_node: str | None = Field(default=None, max_length=64)
    metadata: dict[str, Any] | None = None


class MessageRead(BaseModel):
    """Serialized representation of a stored message."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: uuid.UUID
    session_id: uuid.UUID
    role: str
    agent_node: str | None = None
    content: str
    metadata: dict[str, Any] | None = Field(
        default=None,
        validation_alias="meta",
        serialization_alias="metadata",
    )
    created_at: datetime
