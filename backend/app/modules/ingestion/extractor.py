"""PyMuPDF page-level text extraction."""

import re
from dataclasses import dataclass

import pymupdf


class NonRetryableIngestionError(Exception):
    """Raised when a PDF cannot be ingested (e.g., scanned image-only or corrupted)."""


@dataclass(frozen=True)
class ExtractedPage:
    """Extracted text content for a single PDF page."""

    page_number: int
    text: str


def _normalize_page_text(raw_text: str) -> str:
    # Normalize CRLF, collapse excessive blank lines, keep paragraph structure
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


class PyMuPDFExtractor:
    """Extracts normalized text page-by-page using PyMuPDF (fitz)."""

    def extract_pages(self, pdf_bytes: bytes) -> list[ExtractedPage]:
        try:
            doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
        except Exception as exc:
            raise NonRetryableIngestionError(
                "Unable to open PDF bytes for text extraction."
            ) from exc

        pages: list[ExtractedPage] = []
        try:
            for idx in range(doc.page_count):
                page = doc.load_page(idx)
                text = _normalize_page_text(page.get_text("text"))
                if text:
                    pages.append(ExtractedPage(page_number=idx + 1, text=text))
        finally:
            doc.close()

        if not pages:
            raise NonRetryableIngestionError(
                "No extractable text found in PDF. Scanned image-only PDFs without a text layer are not supported."
            )
        return pages
