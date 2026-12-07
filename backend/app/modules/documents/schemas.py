"""Pydantic v2 schemas for document management and uploads."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.modules.jobs.schemas import JobResponse


class DocumentJobSummary(BaseModel):
    """Lightweight processing status attached to a document record."""

    id: UUID
    status: str
    stage: str
    progress_pct: int
    error_message: str | None = None


class DocumentResponse(BaseModel):
    """Organization document metadata response."""

    id: UUID
    organization_id: UUID
    original_filename: str
    file_size_bytes: int
    page_count: int
    status: str
    error_message: str | None = None
    indexed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    latest_job: DocumentJobSummary | None = None


class DocumentUploadResponse(BaseModel):
    """202 Accepted response after storing a PDF and queueing ingestion."""

    document: DocumentResponse
    job: JobResponse


class DocumentListResponse(BaseModel):
    """Paginated organization document listing with quota metadata."""

    items: list[DocumentResponse]
    total: int
    page: int
    page_size: int
    max_documents: int
