import json
from collections.abc import AsyncGenerator

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse

from app.api.deps import CheckpointerDep, DbSession, LLMDep, VectorStoreDep
from app.schemas.research import ResearchRunRequest, ResearchRunResponse
from app.services.research_service import ResearchService

router = APIRouter(prefix="/research", tags=["research"])


def _format_sse(event_name: str, data: dict) -> str:
    """Format a dictionary payload as a standard Server-Sent Events (SSE) frame."""
    return f"event: {event_name}\ndata: {json.dumps(data)}\n\n"


@router.post("", response_model=ResearchRunResponse, status_code=status.HTTP_201_CREATED)
async def run_research(
    payload: ResearchRunRequest,
    db: DbSession,
    llm: LLMDep,
    vector_store: VectorStoreDep,
    checkpointer: CheckpointerDep,
) -> ResearchRunResponse:
    """Run the LangGraph research workflow and persist all steps to PostgreSQL."""
    service = ResearchService(
        db=db,
        llm=llm,
        vector_store=vector_store,
        checkpointer=checkpointer,
    )
    try:
        return await service.run_research(
            query=payload.query,
            title=payload.title,
            max_iterations=payload.max_iterations,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Research workflow failed: {exc}",
        ) from exc


@router.post("/stream")
async def stream_research(
    payload: ResearchRunRequest,
    db: DbSession,
    llm: LLMDep,
    vector_store: VectorStoreDep,
    checkpointer: CheckpointerDep,
) -> StreamingResponse:
    """Stream live LangGraph node updates over Server-Sent Events (SSE)."""
    service = ResearchService(
        db=db,
        llm=llm,
        vector_store=vector_store,
        checkpointer=checkpointer,
    )

    async def event_generator() -> AsyncGenerator[str, None]:
        async for event in service.stream_research(
            query=payload.query,
            title=payload.title,
            max_iterations=payload.max_iterations,
            raise_on_error=False,
        ):
            yield _format_sse(event["event"], event["data"])

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
