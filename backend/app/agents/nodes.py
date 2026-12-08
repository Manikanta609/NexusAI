import uuid
from typing import Any

from app.agents.prompts import (
    FINAL_ANSWER_SYSTEM_PROMPT,
    PLANNER_SYSTEM_PROMPT,
    RESEARCHER_SYSTEM_PROMPT,
    REVIEWER_SYSTEM_PROMPT,
    ResearchPlan,
    ReviewDecision,
)
from app.agents.state import ResearchState
from app.rag.vector_store import RetrievedChunk, VectorStore
from app.services.gemini_client import LLMClient


def _format_retrieved_context(chunks: list[RetrievedChunk]) -> str:
    """Format retrieved ChromaDB chunks into a citation-friendly prompt section."""
    if not chunks:
        return "No matching documents found in the knowledge base."
    formatted = []
    for chunk in chunks:
        formatted.append(f"[Source: {chunk.filename}, chunk {chunk.chunk_index}]\n{chunk.text}")
    return "\n\n---\n\n".join(formatted)


class ResearchNodes:
    """Collection of LangGraph node functions wired to an LLM client and optional RAG store."""

    def __init__(
        self,
        llm: LLMClient,
        vector_store: VectorStore | None = None,
    ) -> None:
        self.llm = llm
        self.vector_store = vector_store

    async def planner(self, state: ResearchState) -> dict[str, Any]:
        """Read `query` and produce a structured list of `plan` sub-questions."""
        result = await self.llm.generate_json(
            system_prompt=PLANNER_SYSTEM_PROMPT,
            user_prompt=f"Research query:\n{state['query']}",
            schema=ResearchPlan,
        )
        return {"plan": result.sub_questions}

    async def researcher(self, state: ResearchState) -> dict[str, Any]:
        """Retrieve relevant knowledge base chunks and research the `plan`."""
        next_iteration = state["iteration"] + 1
        plan_bullets = "\n".join(f"- {q}" for q in state["plan"])
        feedback_section = (
            f"\n\nReviewer feedback to address:\n{state['review_feedback']}"
            if state["review_feedback"]
            else ""
        )
        prior_notes = "\n\n".join(state["notes"]) if state["notes"] else "None yet."

        retrieved_chunks: list[RetrievedChunk] = []
        if self.vector_store is not None:
            search_query = state["query"]
            if state["review_feedback"]:
                search_query = f"{search_query}\n{state['review_feedback']}"
            elif state["plan"]:
                search_query = f"{search_query}\n" + " ".join(state["plan"])

            raw_sid = state.get("session_id")
            sid = uuid.UUID(raw_sid) if raw_sid else None
            retrieved_chunks = await self.vector_store.query(
                query_text=search_query,
                top_k=4,
                session_id=sid,
            )

        context_section = _format_retrieved_context(retrieved_chunks)
        sources = [
            {
                "document_id": chunk.document_id,
                "filename": chunk.filename,
                "chunk_index": chunk.chunk_index,
                "excerpt": chunk.text[:160],
            }
            for chunk in retrieved_chunks
        ]

        user_prompt = (
            f"Original query: {state['query']}\n\n"
            f"Research plan:\n{plan_bullets}\n\n"
            f"Knowledge base context:\n{context_section}\n\n"
            f"Previous notes:\n{prior_notes}"
            f"{feedback_section}"
        )
        findings = await self.llm.generate_text(
            system_prompt=RESEARCHER_SYSTEM_PROMPT,
            user_prompt=user_prompt,
        )
        return {
            "notes": [f"### Research Pass {next_iteration}\n{findings}"],
            "sources": sources,
            "iteration": next_iteration,
        }

    async def reviewer(self, state: ResearchState) -> dict[str, Any]:
        """Check whether accumulated `notes` sufficiently answer `query`."""
        all_notes = "\n\n".join(state["notes"])
        user_prompt = f"Original query: {state['query']}\n\nAccumulated notes:\n{all_notes}"
        decision = await self.llm.generate_json(
            system_prompt=REVIEWER_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            schema=ReviewDecision,
        )
        return {
            "is_approved": decision.is_approved,
            "review_feedback": decision.feedback,
        }

    async def final_answer(self, state: ResearchState) -> dict[str, Any]:
        """Synthesize all `notes` into the final Markdown report."""
        all_notes = "\n\n".join(state["notes"])
        user_prompt = f"Original query: {state['query']}\n\nResearch notes:\n{all_notes}"
        report = await self.llm.generate_text(
            system_prompt=FINAL_ANSWER_SYSTEM_PROMPT,
            user_prompt=user_prompt,
        )
        return {"final_answer": report}
