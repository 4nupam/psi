"""PDF validation enforcing mandatory size, page, signature, and integrity rules."""

import hashlib
import os
import re
from dataclasses import dataclass

import pymupdf

from app.core.exceptions import AppError

ALLOWED_MIME_TYPES = {
    "application/pdf",
    "application/x-pdf",
    "binary/octet-stream",
    "application/octet-stream",
}


@dataclass(frozen=True)
class ValidatedPDF:
    """Result of validating an uploaded PDF payload."""

    safe_filename: str
    content_bytes: bytes
    content_sha256: str
    file_size_bytes: int
    page_count: int


def sanitize_filename(raw_filename: str | None) -> str:
    """Strip path components and unsafe characters while preserving readable filename."""
    base = os.path.basename((raw_filename or "document.pdf").strip())
    cleaned = re.sub(r"[\x00-\x1f\x7f]+", "", base)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        cleaned = "document.pdf"
    if not cleaned.lower().endswith(".pdf"):
        cleaned = f"{cleaned}.pdf"
    return cleaned[:255]


def validate_pdf_upload(
    *,
    filename: str | None,
    content_type: str | None,
    data: bytes,
    max_size_bytes: int,
    max_pages: int,
) -> ValidatedPDF:
    """Validate uploaded PDF bytes against mandatory limits and structural integrity."""
    safe_name = sanitize_filename(filename)

    if not data:
        raise AppError(
            code="INVALID_PDF_FILE",
            message="Uploaded file is empty.",
            status_code=400,
        )

    size_bytes = len(data)
    if size_bytes > max_size_bytes:
        max_mb = round(max_size_bytes / (1024 * 1024), 1)
        raise AppError(
            code="FILE_SIZE_EXCEEDED",
            message=f"PDF exceeds the maximum allowed file size of {max_mb} MB.",
            status_code=413,
            details={"max_bytes": max_size_bytes, "actual_bytes": size_bytes},
        )

    if content_type and content_type.lower() not in ALLOWED_MIME_TYPES:
        raise AppError(
            code="INVALID_PDF_FILE",
            message=f"Unsupported content type '{content_type}'. Only PDF files are allowed.",
            status_code=400,
        )

    if not data.lstrip().startswith(b"%PDF-"):
        raise AppError(
            code="INVALID_PDF_FILE",
            message="File does not have a valid PDF signature (%PDF-).",
            status_code=400,
        )

    try:
        pdf_doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise AppError(
            code="INVALID_PDF_FILE",
            message="Uploaded file could not be parsed as a valid PDF.",
            status_code=400,
        ) from exc

    try:
        if pdf_doc.needs_pass:
            raise AppError(
                code="INVALID_PDF_FILE",
                message="Password-protected or encrypted PDFs are not supported.",
                status_code=400,
            )

        page_count = pdf_doc.page_count
        if page_count < 1:
            raise AppError(
                code="INVALID_PDF_FILE",
                message="PDF contains zero pages.",
                status_code=400,
            )

        if page_count > max_pages:
            raise AppError(
                code="PAGE_LIMIT_EXCEEDED",
                message=f"PDF has {page_count} pages, exceeding the maximum limit of {max_pages} pages.",
                status_code=422,
                details={"max_pages": max_pages, "actual_pages": page_count},
            )
    finally:
        pdf_doc.close()

    sha256_hex = hashlib.sha256(data).hexdigest()
    return ValidatedPDF(
        safe_filename=safe_name,
        content_bytes=data,
        content_sha256=sha256_hex,
        file_size_bytes=size_bytes,
        page_count=page_count,
    )
