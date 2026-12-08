import operator
from typing import Annotated, Any, TypedDict


class ResearchState(TypedDict):
    """Shared state passed between every node in the research LangGraph."""

    query: str
    session_id: str | None
    plan: list[str]
    # Annotated with operator.add so each researcher pass appends instead of overwriting
    notes: Annotated[list[str], operator.add]
    sources: Annotated[list[dict[str, Any]], operator.add]
    review_feedback: str
    is_approved: bool
    iteration: int
    max_iterations: int
    final_answer: str
