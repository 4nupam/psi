"""Business logic for uploading, listing, inspecting, and deleting PDFs."""

from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.deps import AuthenticatedAdmin
from app.core.exceptions import AppError
from app.db.models import Document, DocumentProcessingJob
from app.modules.documents.repository import DocumentRepository
from app.modules.documents.schemas import (
    DocumentJobSummary,
    DocumentListResponse,
    DocumentResponse,
    DocumentUploadResponse,
)
from app.modules.documents.storage import FileStorage, LocalFileStorage
from app.modules.documents.validator import validate_pdf_upload
from app.modules.jobs.repository import JobRepository
from app.modules.jobs.schemas import JobResponse


def _to_doc_response(
    doc: Document, job: DocumentProcessingJob | None
) -> DocumentResponse:
    job_summary = (
        DocumentJobSummary(
            id=job.id,
            status=job.status,
            stage=job.stage,
            progress_pct=job.progress_pct,
            error_message=job.error_message,
        )
        if job is not None
        else None
    )
    return DocumentResponse(
        id=doc.id,
        organization_id=doc.organization_id,
        original_filename=doc.original_filename,
        file_size_bytes=doc.file_size_bytes,
        page_count=doc.page_count,
        status=doc.status,
        error_message=doc.error_message,
        indexed_at=doc.indexed_at,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
        latest_job=job_summary,
    )


class DocumentService:
    """Coordinates PDF validation, private storage, quota enforcement, and job queueing."""

    def __init__(
        self, session: AsyncSession, storage: FileStorage | None = None
    ) -> None:
        self.session = session
        self.settings = get_settings()
        self.repo = DocumentRepository(session)
        self.job_repo = JobRepository(session)
        self.storage = storage or LocalFileStorage(self.settings.storage_path)

    async def upload_pdf(
        self,
        *,
        admin: AuthenticatedAdmin,
        filename: str | None,
        content_type: str | None,
        data: bytes,
    ) -> DocumentUploadResponse:
        """Validate PDF limits, save privately, and queue a durable ingestion job."""
        validated = validate_pdf_upload(
            filename=filename,
            content_type=content_type,
            data=data,
            max_size_bytes=self.settings.max_pdf_size_bytes,
            max_pages=self.settings.max_pages_per_pdf,
        )

        org = await self.repo.lock_organization(admin.organization_id)
        max_docs = org.max_documents if org is not None else self.settings.max_docs_per_org

        current_count = await self.repo.count_active_for_org(admin.organization_id)
        if current_count >= max_docs:
            raise AppError(
                code="DOCUMENT_LIMIT_EXCEEDED",
                message=(
                    f"Organization has reached the maximum limit of {max_docs} PDF documents. "
                    "Delete an existing document before uploading a new one."
                ),
                status_code=422,
                details={"limit": max_docs, "current": current_count},
            )

        if await self.repo.exists_by_sha256(
            admin.organization_id, validated.content_sha256
        ):
            raise AppError(
                code="DUPLICATE_DOCUMENT",
                message="An identical PDF document has already been uploaded to your organization.",
                status_code=409,
            )

        doc_id = uuid4()
        storage_key = self.storage.build_key(admin.organization_id, doc_id)
        self.storage.save_bytes(storage_key, validated.content_bytes)

        try:
            doc = Document(
                id=doc_id,
                organization_id=admin.organization_id,
                uploaded_by_user_id=admin.user_id,
                original_filename=validated.safe_filename,
                storage_key=storage_key,
                content_sha256=validated.content_sha256,
                file_size_bytes=validated.file_size_bytes,
                page_count=validated.page_count,
                status="queued",
            )
            self.session.add(doc)
            await self.session.flush()

            job = DocumentProcessingJob(
                organization_id=admin.organization_id,
                document_id=doc.id,
                status="queued",
                stage="queued",
                progress_pct=0,
            )
            self.session.add(job)
            await self.session.commit()
            await self.session.refresh(doc)
            await self.session.refresh(job)
        except Exception:
            await self.session.rollback()
            self.storage.delete_file(storage_key)
            raise

        return DocumentUploadResponse(
            document=_to_doc_response(doc, job),
            job=JobResponse(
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
            ),
        )

    async def list_documents(
        self, *, admin: AuthenticatedAdmin, page: int, page_size: int
    ) -> DocumentListResponse:
        docs, total = await self.repo.list_for_org(
            admin.organization_id, page=page, page_size=page_size
        )
        latest_jobs = await self.job_repo.get_latest_for_documents(
            admin.organization_id, [d.id for d in docs]
        )
        return DocumentListResponse(
            items=[_to_doc_response(d, latest_jobs.get(d.id)) for d in docs],
            total=total,
            page=page,
            page_size=page_size,
            max_documents=admin.max_documents,
        )

    async def get_document(
        self, *, admin: AuthenticatedAdmin, document_id: UUID
    ) -> DocumentResponse:
        doc = await self.repo.get_by_id_for_org(document_id, admin.organization_id)
        if doc is None or doc.status == "deleting":
            raise AppError(
                code="DOCUMENT_NOT_FOUND",
                message="Document not found.",
                status_code=404,
            )
        latest_jobs = await self.job_repo.get_latest_for_documents(
            admin.organization_id, [doc.id]
        )
        return _to_doc_response(doc, latest_jobs.get(doc.id))

    async def delete_document(
        self, *, admin: AuthenticatedAdmin, document_id: UUID
    ) -> dict[str, str]:
        doc = await self.repo.get_by_id_for_org(document_id, admin.organization_id)
        if doc is None:
            raise AppError(
                code="DOCUMENT_NOT_FOUND",
                message="Document not found.",
                status_code=404,
            )
        storage_key = doc.storage_key
        await self.repo.delete_for_org(doc)
        await self.session.commit()
        self.storage.delete_file(storage_key)
        return {"message": "Document deleted successfully."}
