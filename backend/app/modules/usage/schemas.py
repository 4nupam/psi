"""Pydantic v2 schemas for usage metrics and dashboard overview."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class UsageLogEntry(BaseModel):
    """Recent query telemetry entry (anonymized, tenant-scoped)."""

    id: UUID
    assistant_id: UUID | None = None
    assistant_name: str | None = None
    question_type: str
    answer_status: str
    needs_human_review: bool
    decision_count: int
    latency_ms: int
    created_at: datetime


class UsageSummaryResponse(BaseModel):
    """Aggregated visitor assistant usage counts."""

    total_asked: int
    answered: int
    insufficient_information: int
    needs_human_review: int
    error: int
    avg_latency_ms: float
    recent_logs: list[UsageLogEntry]


class DashboardResponse(BaseModel):
    """Organization dashboard overview aggregating documents, assistants, and usage."""

    organization_id: UUID
    organization_name: str
    organization_slug: str
    documents_total: int
    documents_indexed: int
    documents_processing: int
    documents_failed: int
    max_documents: int
    assistants_count: int
    usage: UsageSummaryResponse
