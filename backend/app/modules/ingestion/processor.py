"""Transaction-safe document ingestion processor coordinated by the worker."""

import logging
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import bind_tenant_rls
from app.db.models import Document, DocumentChunk
from app.modules.documents.storage import FileStorage, LocalFileStorage
from app.modules.ingestion.chunker import PageAwareChunker
from app.modules.ingestion.embedder import EmbeddingProvider, get_embedding_provider
from app.modules.ingestion.extractor import NonRetryableIngestionError, PyMuPDFExtractor
from app.modules.jobs.repository import JobRepository

logger = logging.getLogger("app.ingestion.processor")


class DocumentIngestionProcessor:
    """Executes extraction -> chunking -> embedding -> atomic pgvector indexing."""

    def __init__(
        self,
        *,
        storage: FileStorage | None = None,
        extractor: PyMuPDFExtractor | None = None,
        chunker: PageAwareChunker | None = None,
        embedder: EmbeddingProvider | None = None,
    ) -> None:
        settings = get_settings()
        self.storage = storage or LocalFileStorage(settings.storage_path)
        self.extractor = extractor or PyMuPDFExtractor()
        self.chunker = chunker or PageAwareChunker()
        self.embedder = embedder or get_embedding_provider()

    async def process_job(
        self,
        session: AsyncSession,
        *,
        job_id: UUID,
        organization_id: UUID,
        document_id: UUID,
    ) -> str:
        """Process one claimed job. Returns final job status ('succeeded'|'queued'|'failed')."""
        await bind_tenant_rls(session, organization_id)
        job_repo = JobRepository(session)

        doc = (
            await session.execute(
                select(Document).where(
                    Document.id == document_id,
                    Document.organization_id == organization_id,
                )
            )
        ).scalar_one_or_none()
        if doc is None:
            await job_repo.mark_failed_or_requeue(
                job_id=job_id,
                organization_id=organization_id,
                error_message="Parent document no longer exists.",
                retryable=False,
            )
            await session.commit()
            return "failed"

        doc.status = "processing"
        doc.error_message = None
        await session.commit()

        try:
            # 1. Read PDF & Extract text page-by-page
            await job_repo.update_stage(
                job_id=job_id,
                organization_id=organization_id,
                stage="extracting_text",
                progress_pct=20,
            )
            await session.commit()

            try:
                pdf_bytes = self.storage.read_bytes(doc.storage_key)
            except FileNotFoundError as exc:
                raise NonRetryableIngestionError(
                    "Stored PDF file is missing from private storage."
                ) from exc

            pages = self.extractor.extract_pages(pdf_bytes)

            # 2. Page-aware chunking
            await job_repo.update_stage(
                job_id=job_id,
                organization_id=organization_id,
                stage="chunking",
                progress_pct=45,
            )
            await session.commit()

            chunks = self.chunker.chunk_pages(pages)
            if not chunks:
                raise NonRetryableIngestionError("PDF produced zero text chunks.")

            # 3. Generate embeddings
            await job_repo.update_stage(
                job_id=job_id,
                organization_id=organization_id,
                stage="generating_embeddings",
                progress_pct=70,
            )
            await session.commit()

            embeddings = await self.embedder.embed_documents([c.content for c in chunks])

            # 4. Atomic replacement of chunks + status update
            await job_repo.update_stage(
                job_id=job_id,
                organization_id=organization_id,
                stage="indexing_vectors",
                progress_pct=90,
            )
            await session.execute(
                delete(DocumentChunk).where(
                    DocumentChunk.document_id == doc.id,
                    DocumentChunk.organization_id == organization_id,
                )
            )

            chunk_rows = [
                DocumentChunk(
                    organization_id=organization_id,
                    document_id=doc.id,
                    document_name=doc.original_filename,
                    page_number=chunk.page_number,
                    chunk_index=chunk.chunk_index,
                    content=chunk.content,
                    token_count=chunk.token_count,
                    embedding=vec,
                    chunk_metadata=chunk.metadata,
                )
                for chunk, vec in zip(chunks, embeddings, strict=True)
            ]
            session.add_all(chunk_rows)

            doc.status = "indexed"
            doc.error_message = None
            doc.indexed_at = datetime.now(UTC)
            await job_repo.mark_succeeded(job_id=job_id, organization_id=organization_id)
            await session.commit()

            logger.info(
                "Indexed document %s (%d chunks) for org %s",
                doc.id,
                len(chunk_rows),
                organization_id,
            )
            return "succeeded"

        except NonRetryableIngestionError as exc:
            await session.rollback()
            await bind_tenant_rls(session, organization_id)
            doc_retry = (
                await session.execute(
                    select(Document).where(
                        Document.id == document_id,
                        Document.organization_id == organization_id,
                    )
                )
            ).scalar_one_or_none()
            if doc_retry is not None:
                doc_retry.status = "failed"
                doc_retry.error_message = str(exc)
            final_status = await job_repo.mark_failed_or_requeue(
                job_id=job_id,
                organization_id=organization_id,
                error_message=str(exc),
                retryable=False,
            )
            await session.commit()
            logger.warning("Non-retryable failure on doc %s: %s", document_id, exc)
            return final_status

        except Exception as exc:
            await session.rollback()
            await bind_tenant_rls(session, organization_id)
            final_status = await job_repo.mark_failed_or_requeue(
                job_id=job_id,
                organization_id=organization_id,
                error_message=f"Processing error: {exc}",
                retryable=True,
            )
            doc_retry = (
                await session.execute(
                    select(Document).where(
                        Document.id == document_id,
                        Document.organization_id == organization_id,
                    )
                )
            ).scalar_one_or_none()
            if doc_retry is not None:
                doc_retry.status = "failed" if final_status == "failed" else "queued"
                doc_retry.error_message = str(exc)[:1000]
            await session.commit()
            logger.exception("Ingestion failed for doc %s", document_id)
            return final_status
