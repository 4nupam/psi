"""Pydantic v2 schemas for processing jobs."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class JobResponse(BaseModel):
    """Status snapshot for a document processing job."""

    id: UUID
    organization_id: UUID
    document_id: UUID
    status: str
    stage: str
    progress_pct: int
    attempt_count: int
    max_attempts: int
    error_message: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
