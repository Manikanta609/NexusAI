from typing import TypeVar

import pytest
from pydantic import BaseModel

from app.agents.graph import build_research_graph
from app.agents.prompts import ResearchPlan, ReviewDecision
from app.agents.state import ResearchState
from app.api.deps import get_llm_client
from app.core.config import Settings
from app.main import app
from app.services.gemini_client import GeminiClient, LLMConfigurationError

T = TypeVar("T", bound=BaseModel)


class FakeLLMClient:
    """Deterministic LLM double for testing LangGraph routing and DB persistence."""

    def __init__(self, approve_on_review_call: int = 2) -> None:
        self.approve_on_review_call = approve_on_review_call
        self.review_calls = 0
        self.research_calls = 0

    async def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: type[T],
    ) -> T:
        if schema is ResearchPlan:
            return ResearchPlan(
                sub_questions=[
                    "What is the core architecture?",
                    "How does state flow between nodes?",
                ]
            )  # type: ignore[return-value]

        if schema is ReviewDecision:
            self.review_calls += 1
            if self.review_calls >= self.approve_on_review_call:
                return ReviewDecision(
                    is_approved=True,
                    feedback="All sub-questions are covered with examples.",
                )  # type: ignore[return-value]
            return ReviewDecision(
                is_approved=False,
                feedback="Add a concrete example of conditional edges.",
            )  # type: ignore[return-value]

        raise ValueError(f"Unexpected schema in FakeLLMClient: {schema}")

    async def generate_text(self, system_prompt: str, user_prompt: str) -> str:
        if "Synthesizer" in system_prompt:
            return "# Final Report\n\nSynthesized findings with conditional edge example."
        self.research_calls += 1
        return f"Findings from research pass {self.research_calls}."


async def test_graph_loops_back_when_reviewer_rejects():
    llm = FakeLLMClient(approve_on_review_call=2)
    graph = build_research_graph(llm)

    initial_state: ResearchState = {
        "query": "Explain LangGraph conditional routing",
        "session_id": None,
        "plan": [],
        "notes": [],
        "sources": [],
        "review_feedback": "",
        "is_approved": False,
        "iteration": 0,
        "max_iterations": 3,
        "final_answer": "",
    }
    result = await graph.ainvoke(
        initial_state,
        config={"configurable": {"thread_id": "unit-loop-test"}},
    )

    assert result["iteration"] == 2
    assert len(result["notes"]) == 2
    assert result["is_approved"] is True
    assert "Final Report" in result["final_answer"]


async def test_graph_stops_at_max_iterations():
    # Reviewer never approves (threshold=99), but max_iterations=1 stops the loop safely
    llm = FakeLLMClient(approve_on_review_call=99)
    graph = build_research_graph(llm)

    initial_state: ResearchState = {
        "query": "Explain LangGraph safety caps",
        "session_id": None,
        "plan": [],
        "notes": [],
        "sources": [],
        "review_feedback": "",
        "is_approved": False,
        "iteration": 0,
        "max_iterations": 1,
        "final_answer": "",
    }
    result = await graph.ainvoke(
        initial_state,
        config={"configurable": {"thread_id": "unit-cap-test"}},
    )

    assert result["iteration"] == 1
    assert result["is_approved"] is False
    assert "Final Report" in result["final_answer"]


async def test_post_research_persists_steps_and_final_report(client):
    import chromadb

    from app.api.deps import get_vector_store
    from app.rag.vector_store import ChromaVectorStore

    class _EmptyEmbedder:
        async def embed_texts(self, texts: list[str]) -> list[list[float]]:
            return [[0.1, 0.1, 0.1, 0.1] for _ in texts]

    fake_llm = FakeLLMClient(approve_on_review_call=2)
    ephemeral_store = ChromaVectorStore(
        persist_dir=":memory:",
        collection_name="test_empty",
        embedder=_EmptyEmbedder(),
        client=chromadb.EphemeralClient(),
    )
    app.dependency_overrides[get_llm_client] = lambda: fake_llm
    app.dependency_overrides[get_vector_store] = lambda: ephemeral_store

    response = await client.post(
        "/api/v1/research",
        json={
            "query": "How does LangGraph connect with FastAPI?",
            "max_iterations": 3,
        },
    )
    assert response.status_code == 201
    data = response.json()
    session_id = data["session_id"]

    assert data["status"] == "completed"
    assert data["langgraph_thread_id"] == session_id
    assert "Final Report" in data["final_report"]
    assert [s["agent_node"] for s in data["steps"]] == [
        "planner",
        "researcher",
        "reviewer",
        "researcher",
        "reviewer",
        "final_answer",
    ]

    # Verify all messages were persisted in PostgreSQL/SQLAlchemy session history
    session_resp = await client.get(f"/api/v1/sessions/{session_id}")
    assert session_resp.status_code == 200
    session_data = session_resp.json()
    assert session_data["status"] == "completed"
    assert session_data["final_report"] == data["final_report"]

    roles = [m["role"] for m in session_data["messages"]]
    assert roles == [
        "user",
        "agent_step",
        "agent_step",
        "agent_step",
        "agent_step",
        "agent_step",
        "agent_step",
        "assistant",
    ]


def test_missing_gemini_key_raises_configuration_error():
    with pytest.raises(LLMConfigurationError):
        GeminiClient(api_key="your_gemini_api_key_here")


async def test_post_research_without_gemini_key_returns_503(client, monkeypatch):
    monkeypatch.setattr(
        "app.api.deps.get_settings",
        lambda: Settings(GEMINI_API_KEY=""),
    )
    response = await client.post(
        "/api/v1/research",
        json={"query": "Test missing API key handling"},
    )
    assert response.status_code == 503
    assert "GEMINI_API_KEY" in response.json()["detail"]
