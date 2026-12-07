"""FastAPI router for organization PDF upload, listing, inspection, and deletion."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_db_session
from app.core.deps import AuthenticatedAdmin, get_current_admin
from app.core.exceptions import AppError
from app.modules.documents.schemas import (
    DocumentListResponse,
    DocumentResponse,
    DocumentUploadResponse,
)
from app.modules.documents.service import DocumentService

router = APIRouter(prefix="/api/v1/documents", tags=["Documents"])


@router.post(
    "/upload",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_document(
    admin: Annotated[AuthenticatedAdmin, Depends(get_current_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    file: Annotated[UploadFile, File(...)],
) -> DocumentUploadResponse:
    """Upload a PDF (<=10 MB, <=20 pages, <=10 docs/org) and queue indexing."""
    settings = get_settings()
    max_bytes = settings.max_pdf_size_bytes

    # Read up to max_bytes + 1 so oversized uploads fail fast without buffering huge files
    chunks: list[bytes] = []
    total_read = 0
    while True:
        block = await file.read(1024 * 1024)
        if not block:
            break
        total_read += len(block)
        if total_read > max_bytes:
            max_mb = round(max_bytes / (1024 * 1024), 1)
            raise AppError(
                code="FILE_SIZE_EXCEEDED",
                message=f"PDF exceeds the maximum allowed file size of {max_mb} MB.",
                status_code=413,
                details={"max_bytes": max_bytes, "actual_bytes": total_read},
            )
        chunks.append(block)

    data = b"".join(chunks)
    return await DocumentService(session).upload_pdf(
        admin=admin,
        filename=file.filename,
        content_type=file.content_type,
        data=data,
    )


@router.get("", response_model=DocumentListResponse)
async def list_documents(
    admin: Annotated[AuthenticatedAdmin, Depends(get_current_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> DocumentListResponse:
    """List organization documents with pagination and latest processing status."""
    return await DocumentService(session).list_documents(
        admin=admin, page=page, page_size=page_size
    )


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: UUID,
    admin: Annotated[AuthenticatedAdmin, Depends(get_current_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> DocumentResponse:
    """Get metadata and processing state for a single organization document."""
    return await DocumentService(session).get_document(
        admin=admin, document_id=document_id
    )


@router.delete("/{document_id}")
async def delete_document(
    document_id: UUID,
    admin: Annotated[AuthenticatedAdmin, Depends(get_current_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> dict[str, str]:
    """Delete an organization document, its chunks/jobs, and its private PDF file."""
    return await DocumentService(session).delete_document(
        admin=admin, document_id=document_id
    )
