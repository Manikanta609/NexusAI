import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.message import MessageRead


class SessionCreate(BaseModel):
    """Request body for creating a new research session."""

    title: str | None = Field(default=None, max_length=255)
    initial_query: str = Field(..., min_length=1)


class SessionRead(BaseModel):
    """Summary representation of a research session."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    initial_query: str
    status: str
    final_report: str | None = None
    langgraph_thread_id: str | None = None
    created_at: datetime
    updated_at: datetime


class SessionDetailRead(SessionRead):
    """Detailed session view including ordered messages."""

    messages: list[MessageRead] = []


class SessionStateRead(BaseModel):
    """Persisted LangGraph checkpoint snapshot for a research session."""

    session_id: uuid.UUID
    thread_id: str | None = None
    checkpoint_id: str | None = None
    next_nodes: list[str] = []
    values: dict[str, Any] = {}
