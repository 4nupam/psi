"""Repository for durable PostgreSQL-backed document processing jobs."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import DocumentProcessingJob


class JobRepository:
    """Manages durable job creation, locking, and progress transitions."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id_for_org(
        self, job_id: UUID, organization_id: UUID
    ) -> DocumentProcessingJob | None:
        stmt = select(DocumentProcessingJob).where(
            DocumentProcessingJob.id == job_id,
            DocumentProcessingJob.organization_id == organization_id,
        )
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def get_latest_for_documents(
        self, organization_id: UUID, document_ids: list[UUID]
    ) -> dict[UUID, DocumentProcessingJob]:
        if not document_ids:
            return {}
        stmt = (
            select(DocumentProcessingJob)
            .where(
                DocumentProcessingJob.organization_id == organization_id,
                DocumentProcessingJob.document_id.in_(document_ids),
            )
            .order_by(DocumentProcessingJob.created_at.desc())
        )
        rows = (await self.session.execute(stmt)).scalars().all()
        latest: dict[UUID, DocumentProcessingJob] = {}
        for row in rows:
            if row.document_id not in latest:
                latest[row.document_id] = row
        return latest

    async def claim_next_queued_job(self) -> DocumentProcessingJob | None:
        """Atomically claim the oldest queued job using FOR UPDATE SKIP LOCKED."""
        stmt = (
            select(DocumentProcessingJob)
            .where(DocumentProcessingJob.status == "queued")
            .order_by(DocumentProcessingJob.created_at.asc())
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        job = (await self.session.execute(stmt)).scalar_one_or_none()
        if job is None:
            return None

        now = datetime.now(UTC)
        job.status = "running"
        job.stage = "extracting_text"
        job.progress_pct = 10
        job.attempt_count += 1
        job.locked_at = now
        if job.started_at is None:
            job.started_at = now
        job.error_message = None
        await self.session.flush()
        return job

    async def update_stage(
        self,
        *,
        job_id: UUID,
        organization_id: UUID,
        stage: str,
        progress_pct: int,
    ) -> None:
        stmt = (
            update(DocumentProcessingJob)
            .where(
                DocumentProcessingJob.id == job_id,
                DocumentProcessingJob.organization_id == organization_id,
            )
            .values(stage=stage, progress_pct=progress_pct)
        )
        await self.session.execute(stmt)

    async def mark_succeeded(self, *, job_id: UUID, organization_id: UUID) -> None:
        now = datetime.now(UTC)
        stmt = (
            update(DocumentProcessingJob)
            .where(
                DocumentProcessingJob.id == job_id,
                DocumentProcessingJob.organization_id == organization_id,
            )
            .values(
                status="succeeded",
                stage="completed",
                progress_pct=100,
                completed_at=now,
                error_message=None,
            )
        )
        await self.session.execute(stmt)

    async def mark_failed_or_requeue(
        self,
        *,
        job_id: UUID,
        organization_id: UUID,
        error_message: str,
        retryable: bool,
    ) -> str:
        """Mark job failed or requeue if attempts remain. Returns final job status."""
        job = await self.get_by_id_for_org(job_id, organization_id)
        if job is None:
            return "failed"

        if retryable and job.attempt_count < job.max_attempts:
            job.status = "queued"
            job.stage = "queued"
            job.progress_pct = 0
            job.locked_at = None
            job.error_message = error_message[:1000]
            await self.session.flush()
            return "queued"

        job.status = "failed"
        job.stage = "failed"
        job.completed_at = datetime.now(UTC)
        job.error_message = error_message[:1000]
        await self.session.flush()
        return "failed"
