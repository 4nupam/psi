"""Unit tests for mandatory PDF validation limits and filename sanitization."""

import pymupdf
import pytest

from app.core.exceptions import AppError
from app.modules.documents.validator import sanitize_filename, validate_pdf_upload


def _build_pdf_bytes(num_pages: int = 1, text_prefix: str = "Sample Page") -> bytes:
    doc = pymupdf.open()
    for i in range(num_pages):
        page = doc.new_page()
        page.insert_text((72, 72), f"{text_prefix} {i + 1}")
    data = doc.tobytes()
    doc.close()
    return data


def test_sanitize_filename_strips_traversal_and_adds_extension() -> None:
    assert sanitize_filename("../../etc/passwd") == "passwd.pdf"
    assert sanitize_filename("Scholarship Rules.PDF") == "Scholarship Rules.PDF"
    assert sanitize_filename("") == "document.pdf"


def test_valid_pdf_passes_all_checks() -> None:
    pdf_bytes = _build_pdf_bytes(num_pages=3)
    res = validate_pdf_upload(
        filename="Scholarship_Rules.pdf",
        content_type="application/pdf",
        data=pdf_bytes,
        max_size_bytes=10 * 1024 * 1024,
        max_pages=20,
    )
    assert res.page_count == 3
    assert res.safe_filename == "Scholarship_Rules.pdf"
    assert len(res.content_sha256) == 64


def test_rejects_non_pdf_magic_bytes_and_corrupted_pdf() -> None:
    with pytest.raises(AppError) as exc_info:
        validate_pdf_upload(
            filename="fake.pdf",
            content_type="application/pdf",
            data=b"<html>not a pdf</html>",
            max_size_bytes=10 * 1024 * 1024,
            max_pages=20,
        )
    assert exc_info.value.code == "INVALID_PDF_FILE"
    assert exc_info.value.status_code == 400

    with pytest.raises(AppError) as exc_corrupt:
        validate_pdf_upload(
            filename="corrupt.pdf",
            content_type="application/pdf",
            data=b"%PDF-1.7\ncorrupted-garbage-bytes",
            max_size_bytes=10 * 1024 * 1024,
            max_pages=20,
        )
    assert exc_corrupt.value.code == "INVALID_PDF_FILE"


def test_rejects_oversized_pdf_over_10mb() -> None:
    with pytest.raises(AppError) as exc_info:
        validate_pdf_upload(
            filename="huge.pdf",
            content_type="application/pdf",
            data=b"%PDF-1.4\n" + b"0" * (10 * 1024 * 1024),
            max_size_bytes=10 * 1024 * 1024,
            max_pages=20,
        )
    assert exc_info.value.code == "FILE_SIZE_EXCEEDED"
    assert exc_info.value.status_code == 413


def test_rejects_pdf_over_20_pages() -> None:
    pdf_21 = _build_pdf_bytes(num_pages=21)
    with pytest.raises(AppError) as exc_info:
        validate_pdf_upload(
            filename="too_long.pdf",
            content_type="application/pdf",
            data=pdf_21,
            max_size_bytes=10 * 1024 * 1024,
            max_pages=20,
        )
    assert exc_info.value.code == "PAGE_LIMIT_EXCEEDED"
    assert exc_info.value.status_code == 422
