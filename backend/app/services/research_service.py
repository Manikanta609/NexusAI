import uuid
from collections.abc import AsyncGenerator
from typing import Any

from langgraph.checkpoint.base import BaseCheckpointSaver
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.graph import build_research_graph
from app.agents.state import ResearchState
from app.models.message import Message
from app.models.research_session import ResearchSession
from app.rag.vector_store import VectorStore
from app.schemas.research import AgentStepSummary, ResearchRunResponse
from app.services.gemini_client import LLMClient


def _summarize_node_update(
    node_name: str,
    update: dict[str, Any],
) -> tuple[str, dict[str, Any]]:
    """Format a LangGraph node state update into readable message content and metadata."""
    if node_name == "planner":
        plan = update.get("plan", [])
        bullets = "\n".join(f"- {item}" for item in plan)
        return f"Planned {len(plan)} sub-questions:\n{bullets}", {"plan": plan}

    if node_name == "researcher":
        iteration = update.get("iteration", 1)
        notes = update.get("notes", [])
        sources = update.get("sources", [])
        latest_note = notes[-1] if notes else ""
        return latest_note, {"iteration": iteration, "sources": sources}

    if node_name == "reviewer":
        approved = bool(update.get("is_approved", False))
        feedback = update.get("review_feedback", "")
        verdict = "Approved" if approved else "Needs another pass"
        return f"{verdict}: {feedback}", {
            "is_approved": approved,
            "feedback": feedback,
        }

    if node_name == "final_answer":
        report = update.get("final_answer", "")
        return "Synthesized final research report.", {"report_length": len(report)}

    return f"Completed node `{node_name}`.", dict(update)


class ResearchService:
    """Coordinates LangGraph execution and persists every step to PostgreSQL."""

    def __init__(
        self,
        db: AsyncSession,
        llm: LLMClient,
        vector_store: VectorStore | None = None,
        checkpointer: BaseCheckpointSaver | None = None,
    ) -> None:
        self.db = db
        self.llm = llm
        self.vector_store = vector_store
        self.checkpointer = checkpointer

    async def stream_research(
        self,
        query: str,
        title: str | None = None,
        max_iterations: int = 2,
        *,
        raise_on_error: bool = False,
    ) -> AsyncGenerator[dict[str, Any], None]:
        """Run the LangGraph workflow, persisting to DB and yielding live progress events."""
        session_id = uuid.uuid4()
        thread_id = str(session_id)
        derived_title = (title or query[:80]).strip()

        session = ResearchSession(
            id=session_id,
            title=derived_title,
            initial_query=query,
            status="running",
            langgraph_thread_id=thread_id,
        )
        self.db.add(session)
        self.db.add(Message(session_id=session_id, role="user", content=query))
        await self.db.commit()

        yield {
            "event": "session_started",
            "data": {
                "session_id": str(session_id),
                "title": derived_title,
                "status": "running",
                "langgraph_thread_id": thread_id,
            },
        }

        graph = build_research_graph(
            self.llm,
            vector_store=self.vector_store,
            checkpointer=self.checkpointer,
        )
        initial_state: ResearchState = {
            "query": query,
            "session_id": str(session_id),
            "plan": [],
            "notes": [],
            "sources": [],
            "review_feedback": "",
            "is_approved": False,
            "iteration": 0,
            "max_iterations": max_iterations,
            "final_answer": "",
        }
        config = {"configurable": {"thread_id": thread_id}}
        final_report = ""

        try:
            async for chunk in graph.astream(
                initial_state,
                config=config,
                stream_mode="updates",
            ):
                for node_name, update in chunk.items():
                    if not isinstance(update, dict):
                        continue
                    content, meta = _summarize_node_update(node_name, update)
                    self.db.add(
                        Message(
                            session_id=session_id,
                            role="agent_step",
                            agent_node=node_name,
                            content=content,
                            meta=meta,
                        )
                    )
                    await self.db.commit()

                    if node_name == "final_answer":
                        final_report = update.get("final_answer", "")

                    yield {
                        "event": "agent_step",
                        "data": {
                            "session_id": str(session_id),
                            "agent_node": node_name,
                            "content": content,
                            "metadata": meta,
                        },
                    }

            session.final_report = final_report
            session.status = "completed"
            self.db.add(
                Message(
                    session_id=session_id,
                    role="assistant",
                    content=final_report,
                )
            )
            await self.db.commit()

            yield {
                "event": "completed",
                "data": {
                    "session_id": str(session_id),
                    "title": derived_title,
                    "status": "completed",
                    "langgraph_thread_id": thread_id,
                    "final_report": final_report,
                },
            }
        except Exception as exc:
            session.status = "failed"
            self.db.add(
                Message(
                    session_id=session_id,
                    role="agent_step",
                    agent_node="error",
                    content=f"Workflow failed: {exc}",
                )
            )
            await self.db.commit()
            yield {
                "event": "error",
                "data": {
                    "session_id": str(session_id),
                    "detail": str(exc),
                },
            }
            if raise_on_error:
                raise

    async def run_research(
        self,
        query: str,
        title: str | None = None,
        max_iterations: int = 2,
    ) -> ResearchRunResponse:
        """Execute the full research workflow and return the aggregated result."""
        steps: list[AgentStepSummary] = []
        completed_data: dict[str, Any] = {}

        async for event in self.stream_research(
            query=query,
            title=title,
            max_iterations=max_iterations,
            raise_on_error=True,
        ):
            if event["event"] == "agent_step":
                payload = event["data"]
                steps.append(
                    AgentStepSummary(
                        agent_node=payload["agent_node"],
                        content=payload["content"],
                        metadata=payload["metadata"],
                    )
                )
            elif event["event"] == "completed":
                completed_data = event["data"]

        return ResearchRunResponse(
            session_id=uuid.UUID(completed_data["session_id"]),
            title=completed_data["title"],
            status=completed_data["status"],
            langgraph_thread_id=completed_data["langgraph_thread_id"],
            final_report=completed_data["final_report"],
            steps=steps,
        )
