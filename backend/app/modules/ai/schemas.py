"""Pydantic v2 schemas for LLM orchestration and public assistant responses."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.modules.decision_engine.schemas import AggregatedDecisionOutcome, CitationRef

QuestionType = Literal[
    "direct_info",
    "policy",
    "procedural",
    "multi_condition_decision",
    "comparison",
    "out_of_scope",
]

AnswerStatus = Literal[
    "answered",
    "insufficient_information",
    "needs_human_review",
    "error",
]


def parse_fact_value(raw: str) -> str | int | float | bool:
    """Convert stringified extracted fact into native bool/int/float/str cleanly."""
    s = raw.strip()
    low = s.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    try:
        if "." not in s:
            return int(s)
    except ValueError:
        pass
    try:
        return float(s)
    except ValueError:
        return s


class ExtractedFact(BaseModel):
    """Key-value fact explicitly supplied in the visitor's question."""

    key: str
    value: str


class QueryAnalysis(BaseModel):
    """Structured Stage-1 output from the LLM question-understanding pass."""

    question_type: QuestionType
    requires_structured_decisions: bool = False
    extracted_facts: list[ExtractedFact] = Field(default_factory=list)
    search_queries: list[str] = Field(min_length=1, max_length=3)

    def facts_dict(self) -> dict[str, Any]:
        return {item.key: parse_fact_value(item.value) for item in self.extracted_facts}


class ChoiceCriterion(BaseModel):
    """Option key and policy criteria description for System 1 Choice decisions."""

    option_key: str
    description: str


class LLMNumericPredicate(BaseModel):
    """Evidence-derived numeric or set rule extracted from retrieved policy text."""

    fact_key: str
    operator: Literal["gte", "gt", "lte", "lt", "eq", "in_set", "not_in_set"]
    threshold_values: list[str] = Field(
        description="Single value (e.g. ['8.0']) or set of allowed values (e.g. ['2', '3'])."
    )
    rule_summary: str


class LLMDecisionTask(BaseModel):
    """Gemini-compatible structured decision decomposition item."""

    decision_id: str
    decision_name: str
    decision_type: Literal["choice", "boolean", "score"]
    instructions: str
    choice_criteria: list[ChoiceCriterion] = Field(default_factory=list)
    score_levels: list[str] = Field(default_factory=list)
    is_disqualifier: bool = False
    required_facts: list[str] = Field(default_factory=list)
    numeric_predicate: LLMNumericPredicate | None = None
    evidence_chunk_indices: list[int] = Field(
        default_factory=list,
        description="1-based indices of retrieved chunks [CHUNK_1], [CHUNK_2], ... backing this rule.",
    )


class LLMDecisionPlan(BaseModel):
    """Gemini-compatible Stage-2 decomposition plan."""

    requires_decisions: bool = False
    combination_mode: Literal[
        "all_of", "any_of", "categorize_and_score", "informational"
    ] = "informational"
    missing_user_inputs: list[str] = Field(default_factory=list)
    tasks: list[LLMDecisionTask] = Field(default_factory=list)


class CitationClaim(BaseModel):
    """Document + page reference emitted by the LLM answer generator."""

    document_name: str
    page_number: int


class GroundedAnswerDraft(BaseModel):
    """Structured Stage-4 output from the LLM synthesis pass."""

    answer: str
    cited_sources: list[CitationClaim] = Field(default_factory=list)
    supported_by_evidence: bool = True


class PublicAskRequest(BaseModel):
    """Visitor question request payload."""

    question: str = Field(min_length=1, max_length=2000)
    visitor_session_id: str | None = Field(default=None, max_length=128)

    @field_validator("question")
    @classmethod
    def validate_non_empty_question(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Question cannot be empty or whitespace only.")
        return cleaned


class PublicAskEnvelopeRequest(PublicAskRequest):
    """Request payload for convenience POST /api/ask endpoint."""

    token: str = Field(min_length=8, max_length=256)


class PublicAskResponse(BaseModel):
    """Complete grounded assistant response with citations and decision summaries."""

    answer: str
    answer_status: AnswerStatus
    needs_human_review: bool = False
    citations: list[CitationRef] = Field(default_factory=list)
    decision_summary: AggregatedDecisionOutcome | None = None
    missing_information: list[str] = Field(default_factory=list)
    conversation_id: UUID | None = None
    latency_ms: int = 0


class PublicMessageItem(BaseModel):
    """Persisted message returned when reloading a visitor conversation."""

    id: UUID
    role: Literal["user", "assistant"]
    content: str
    answer_status: AnswerStatus | None = None
    needs_human_review: bool = False
    citations: list[CitationRef] = Field(default_factory=list)
    decision_summary: AggregatedDecisionOutcome | None = None
    created_at: datetime


class PublicChatHistoryResponse(BaseModel):
    """Chronological conversation history for a visitor session."""

    visitor_session_id: str
    conversation_id: UUID | None = None
    messages: list[PublicMessageItem] = Field(default_factory=list)
