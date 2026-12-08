import uuid

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.api.deps import CheckpointerDep, DbSession
from app.models.message import Message
from app.models.research_session import ResearchSession
from app.schemas.message import MessageCreate, MessageRead
from app.schemas.session import (
    SessionCreate,
    SessionDetailRead,
    SessionRead,
    SessionStateRead,
)

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.post("", response_model=SessionRead, status_code=status.HTTP_201_CREATED)
async def create_session(
    payload: SessionCreate,
    db: DbSession,
) -> ResearchSession:
    """Create a new research session and record the initial user query as its first message."""
    session_id = uuid.uuid4()
    derived_title = payload.title or payload.initial_query[:80].strip()

    research_session = ResearchSession(
        id=session_id,
        title=derived_title,
        initial_query=payload.initial_query,
        status="pending",
        langgraph_thread_id=str(session_id),
    )
    initial_message = Message(
        session_id=session_id,
        role="user",
        content=payload.initial_query,
    )

    db.add(research_session)
    db.add(initial_message)
    await db.commit()
    await db.refresh(research_session)
    return research_session


@router.get("", response_model=list[SessionRead])
async def list_sessions(
    db: DbSession,
    limit: int = 20,
    offset: int = 0,
) -> list[ResearchSession]:
    """List recent research sessions ordered from newest to oldest."""
    stmt = (
        select(ResearchSession)
        .order_by(ResearchSession.created_at.desc())
        .limit(min(limit, 100))
        .offset(max(offset, 0))
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.get("/{session_id}", response_model=SessionDetailRead)
async def get_session(
    session_id: uuid.UUID,
    db: DbSession,
) -> ResearchSession:
    """Fetch a single research session along with its message timeline."""
    stmt = (
        select(ResearchSession)
        .options(selectinload(ResearchSession.messages))
        .where(ResearchSession.id == session_id)
    )
    result = await db.execute(stmt)
    research_session = result.scalar_one_or_none()
    if research_session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research session not found.",
        )
    return research_session


@router.post(
    "/{session_id}/messages",
    response_model=MessageRead,
    status_code=status.HTTP_201_CREATED,
)
async def add_message(
    session_id: uuid.UUID,
    payload: MessageCreate,
    db: DbSession,
) -> Message:
    """Append a message or agent trace step to an existing research session."""
    result = await db.execute(select(ResearchSession.id).where(ResearchSession.id == session_id))
    if result.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research session not found.",
        )

    message = Message(
        session_id=session_id,
        role=payload.role,
        agent_node=payload.agent_node,
        content=payload.content,
        meta=payload.metadata,
    )
    db.add(message)
    await db.commit()
    await db.refresh(message)
    return message


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(
    session_id: uuid.UUID,
    db: DbSession,
) -> None:
    """Delete a research session (cascades to its messages)."""
    result = await db.execute(select(ResearchSession).where(ResearchSession.id == session_id))
    research_session = result.scalar_one_or_none()
    if research_session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research session not found.",
        )
    await db.delete(research_session)
    await db.commit()


@router.get("/{session_id}/state", response_model=SessionStateRead)
async def get_session_state(
    session_id: uuid.UUID,
    db: DbSession,
    checkpointer: CheckpointerDep,
) -> SessionStateRead:
    """Inspect the latest saved LangGraph checkpoint snapshot for a session."""
    result = await db.execute(select(ResearchSession).where(ResearchSession.id == session_id))
    research_session = result.scalar_one_or_none()
    if research_session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research session not found.",
        )

    thread_id = research_session.langgraph_thread_id
    if not thread_id:
        return SessionStateRead(session_id=session_id)

    checkpoint_tuple = await checkpointer.aget_tuple({"configurable": {"thread_id": thread_id}})
    if checkpoint_tuple is None:
        return SessionStateRead(session_id=session_id, thread_id=thread_id)

    checkpoint = checkpoint_tuple.checkpoint
    channel_values = dict(checkpoint.get("channel_values", {}))
    pending_writes = checkpoint_tuple.pending_writes or []
    return SessionStateRead(
        session_id=session_id,
        thread_id=thread_id,
        checkpoint_id=str(checkpoint.get("id")) if checkpoint.get("id") else None,
        next_nodes=[str(item[0]) for item in pending_writes],
        values=channel_values,
    )
