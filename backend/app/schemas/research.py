import uuid
from typing import Any

from pydantic import BaseModel, Field


class ResearchRunRequest(BaseModel):
    """Request payload to execute the LangGraph research workflow."""

    query: str = Field(..., min_length=3)
    title: str | None = Field(default=None, max_length=255)
    max_iterations: int = Field(default=2, ge=1, le=5)


class AgentStepSummary(BaseModel):
    """Summary of a single LangGraph node execution saved during the run."""

    agent_node: str
    content: str
    metadata: dict[str, Any] | None = None


class ResearchRunResponse(BaseModel):
    """Result returned after the LangGraph research workflow finishes."""

    session_id: uuid.UUID
    title: str
    status: str
    langgraph_thread_id: str
    final_report: str
    steps: list[AgentStepSummary]
