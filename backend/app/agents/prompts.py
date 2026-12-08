from pydantic import BaseModel, Field


class ResearchPlan(BaseModel):
    """Structured output returned by the Planner node."""

    sub_questions: list[str] = Field(
        ...,
        min_length=1,
        max_length=5,
        description="Focused sub-questions needed to answer the user's query.",
    )


class ReviewDecision(BaseModel):
    """Structured output returned by the Reviewer node."""

    is_approved: bool = Field(
        ...,
        description="True if the research notes sufficiently answer the query.",
    )
    feedback: str = Field(
        ...,
        description="Specific gaps to fill if not approved, or brief approval note.",
    )


PLANNER_SYSTEM_PROMPT = (
    "You are the Planner in NEXUS AI, a research agent platform. "
    "Break the user's research question into 2 to 4 clear, focused sub-questions "
    "that together cover the topic thoroughly."
)

RESEARCHER_SYSTEM_PROMPT = (
    "You are the Researcher in NEXUS AI. "
    "Answer the planned sub-questions clearly and accurately using structured notes. "
    "When retrieved knowledge base excerpts are provided, ground your findings in them "
    "and cite them inline as [Source: filename, chunk #]. "
    "If reviewer feedback is provided, focus specifically on filling those gaps."
)

REVIEWER_SYSTEM_PROMPT = (
    "You are the Reviewer in NEXUS AI. "
    "Evaluate whether the accumulated research notes thoroughly and accurately answer "
    "the original user query. Approve only if no major gaps remain."
)

FINAL_ANSWER_SYSTEM_PROMPT = (
    "You are the Synthesizer in NEXUS AI. "
    "Write a clear, well-structured Markdown research report answering the user's "
    "original query using the accumulated research notes. Preserve [Source: ...] "
    "citations when present and include a brief Sources section at the end if used."
)
