"""Typed schemas for System 1 decisions, decomposition tasks, and aggregated outcomes."""

from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class CitationRef(BaseModel):
    """Source document and page number backing a decision or answer."""

    document_id: UUID | None = None
    document_name: str
    page_number: int
    snippet: str = ""


class NumericPredicateSpec(BaseModel):
    """Structured rule constraint extracted from retrieved policy evidence (never hardcoded)."""

    fact_key: str
    operator: Literal["gte", "gt", "lte", "lt", "eq", "in_set", "not_in_set"]
    threshold: float | int | str | list[str | int | float]
    rule_summary: str


class DecisionTask(BaseModel):
    """Single independent structured decision task decomposed from user question + evidence."""

    decision_id: str
    decision_name: str
    decision_type: Literal["choice", "boolean", "score"]
    instructions: str
    criteria: dict[str, str] | list[str] = Field(default_factory=dict)
    is_disqualifier: bool = False
    required_facts: list[str] = Field(default_factory=list)
    numeric_predicate: NumericPredicateSpec | None = None
    evidence_chunk_ids: list[UUID] = Field(default_factory=list)


class DecisionPlan(BaseModel):
    """Structured plan emitted by the LLM decomposition stage."""

    requires_decisions: bool = False
    combination_mode: Literal[
        "all_of", "any_of", "categorize_and_score", "informational"
    ] = "informational"
    missing_user_inputs: list[str] = Field(default_factory=list)
    tasks: list[DecisionTask] = Field(default_factory=list)


class DecisionResult(BaseModel):
    """Standardized output of an individual System 1 or evidence-driven decision."""

    decision_id: str
    decision_name: str
    decision_type: Literal["choice", "boolean", "score", "predicate"]
    input_summary: dict[str, Any] = Field(default_factory=dict)
    result: str | bool | int | float | None = None
    status: Literal["decided", "indeterminate", "error"] = "decided"
    confidence: float | None = None
    abstain: bool = False
    prediction_set: list[str] = Field(default_factory=list)
    is_disqualifier: bool = False
    evidence_references: list[CitationRef] = Field(default_factory=list)
    explanation: str


class AggregatedDecisionOutcome(BaseModel):
    """Deterministic combination of independent DecisionResults."""

    question_type: str
    overall_outcome: str
    combination_rule: str
    needs_human_review: bool = False
    missing_information: list[str] = Field(default_factory=list)
    decisions: list[DecisionResult] = Field(default_factory=list)
    summary_text: str = ""
