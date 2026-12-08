import json
import uuid
from typing import TypeVar

import chromadb
from langgraph.checkpoint.memory import MemorySaver
from pydantic import BaseModel

from app.agents.prompts import ResearchPlan, ReviewDecision
from app.api.deps import get_checkpointer, get_llm_client, get_vector_store
from app.main import app
from app.rag.vector_store import ChromaVectorStore

T = TypeVar("T", bound=BaseModel)


class _StreamingFakeLLM:
    def __init__(self) -> None:
        self.review_calls = 0

    async def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: type[T],
    ) -> T:
        if schema is ResearchPlan:
            return ResearchPlan(sub_questions=["How does SSE work?"])  # type: ignore[return-value]
        if schema is ReviewDecision:
            self.review_calls += 1
            if self.review_calls >= 2:
                return ReviewDecision(is_approved=True, feedback="Complete.")  # type: ignore[return-value]
            return ReviewDecision(is_approved=False, feedback="Add detail.")  # type: ignore[return-value]
        raise ValueError(f"Unexpected schema: {schema}")

    async def generate_text(self, system_prompt: str, user_prompt: str) -> str:
        if "Synthesizer" in system_prompt:
            return "# Final Report\n\nSSE streams live updates over HTTP."
        return "Research pass notes on SSE."


class _NoopEmbedder:
    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [[0.1, 0.1, 0.1, 0.1] for _ in texts]


def _parse_sse_frames(raw_body: str) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    for block in raw_body.strip().split("\n\n"):
        if not block.strip():
            continue
        event_name = ""
        data_line = ""
        for line in block.splitlines():
            if line.startswith("event: "):
                event_name = line.removeprefix("event: ").strip()
            elif line.startswith("data: "):
                data_line = line.removeprefix("data: ").strip()
        if event_name and data_line:
            events.append((event_name, json.loads(data_line)))
    return events


async def test_stream_research_emits_sse_events_and_checkpoint_state(client):
    checkpointer = MemorySaver()
    store = ChromaVectorStore(
        persist_dir=":memory:",
        collection_name=f"stream_test_{uuid.uuid4().hex}",
        embedder=_NoopEmbedder(),
        client=chromadb.EphemeralClient(),
    )
    app.dependency_overrides[get_llm_client] = _StreamingFakeLLM
    app.dependency_overrides[get_vector_store] = lambda: store
    app.dependency_overrides[get_checkpointer] = lambda: checkpointer

    resp = await client.post(
        "/api/v1/research/stream",
        json={"query": "How does SSE work in FastAPI?", "max_iterations": 2},
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/event-stream")

    events = _parse_sse_frames(resp.text)
    event_names = [name for name, _ in events]
    assert event_names[0] == "session_started"
    assert event_names[-1] == "completed"

    step_nodes = [payload["agent_node"] for name, payload in events if name == "agent_step"]
    assert step_nodes == [
        "planner",
        "researcher",
        "reviewer",
        "researcher",
        "reviewer",
        "final_answer",
    ]

    session_id = events[0][1]["session_id"]
    assert "Final Report" in events[-1][1]["final_report"]

    # Verify saved LangGraph checkpoint snapshot via GET /sessions/{id}/state
    state_resp = await client.get(f"/api/v1/sessions/{session_id}/state")
    assert state_resp.status_code == 200
    state_data = state_resp.json()
    assert state_data["thread_id"] == session_id
    assert state_data["checkpoint_id"] is not None
    assert state_data["values"]["iteration"] == 2
    assert state_data["values"]["is_approved"] is True
    assert "Final Report" in state_data["values"]["final_answer"]


async def test_get_unknown_session_state_returns_404(client):
    unknown_id = uuid.uuid4()
    resp = await client.get(f"/api/v1/sessions/{unknown_id}/state")
    assert resp.status_code == 404
