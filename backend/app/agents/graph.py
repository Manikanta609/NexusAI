from typing import Literal

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from app.agents.nodes import ResearchNodes
from app.agents.state import ResearchState
from app.rag.vector_store import VectorStore
from app.services.gemini_client import LLMClient


def route_after_review(state: ResearchState) -> Literal["researcher", "final_answer"]:
    """Decide whether to loop back for another research pass or write the final answer."""
    if state["is_approved"] or state["iteration"] >= state["max_iterations"]:
        return "final_answer"
    return "researcher"


def build_research_graph(
    llm: LLMClient,
    vector_store: VectorStore | None = None,
    checkpointer: BaseCheckpointSaver | None = None,
):
    """Build and compile the Planner -> Researcher -> Reviewer -> Final Answer graph."""
    nodes = ResearchNodes(llm, vector_store=vector_store)

    builder = StateGraph(ResearchState)
    builder.add_node("planner", nodes.planner)
    builder.add_node("researcher", nodes.researcher)
    builder.add_node("reviewer", nodes.reviewer)
    builder.add_node("final_answer", nodes.final_answer)

    builder.add_edge(START, "planner")
    builder.add_edge("planner", "researcher")
    builder.add_edge("researcher", "reviewer")
    builder.add_conditional_edges(
        "reviewer",
        route_after_review,
        {
            "researcher": "researcher",
            "final_answer": "final_answer",
        },
    )
    builder.add_edge("final_answer", END)

    return builder.compile(checkpointer=checkpointer or MemorySaver())
