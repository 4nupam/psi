"""FastAPI router for querying durable processing job status."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db_session
from app.core.deps import AuthenticatedAdmin, get_current_admin
from app.core.exceptions import AppError
from app.modules.jobs.repository import JobRepository
from app.modules.jobs.schemas import JobResponse

router = APIRouter(prefix="/api/v1/jobs", tags=["Jobs"])


@router.get("/{job_id}", response_model=JobResponse)
async def get_job_status(
    job_id: UUID,
    admin: Annotated[AuthenticatedAdmin, Depends(get_current_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> JobResponse:
    """Return status and stage progress for an organization-owned processing job."""
    job = await JobRepository(session).get_by_id_for_org(job_id, admin.organization_id)
    if job is None:
        raise AppError(
            code="JOB_NOT_FOUND",
            message="Processing job not found.",
            status_code=404,
        )
    return JobResponse(
        id=job.id,
        organization_id=job.organization_id,
        document_id=job.document_id,
        status=job.status,
        stage=job.stage,
        progress_pct=job.progress_pct,
        attempt_count=job.attempt_count,
        max_attempts=job.max_attempts,
        error_message=job.error_message,
        started_at=job.started_at,
        completed_at=job.completed_at,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )
