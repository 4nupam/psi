"""Unit tests for PyMuPDF extraction and page-aware chunking."""

import pymupdf

from app.modules.ingestion.chunker import PageAwareChunker
from app.modules.ingestion.extractor import ExtractedPage, PyMuPDFExtractor


def test_extractor_preserves_exact_page_numbers() -> None:
    doc = pymupdf.open()
    for p in range(1, 4):
        page = doc.new_page()
        page.insert_text((72, 72), f"Policy content exclusive to page {p}.")
    pdf_bytes = doc.tobytes()
    doc.close()

    pages = PyMuPDFExtractor().extract_pages(pdf_bytes)
    assert [p.page_number for p in pages] == [1, 2, 3]
    assert "exclusive to page 2" in pages[1].text


def test_page_aware_chunker_never_merges_across_pages() -> None:
    pages = [
        ExtractedPage(
            page_number=1,
            text=("Page one policy paragraph. " * 25).strip(),
        ),
        ExtractedPage(
            page_number=2,
            text=("Page two policy paragraph. " * 25).strip(),
        ),
    ]
    chunks = PageAwareChunker(max_chars=300, overlap_chars=50).chunk_pages(pages)
    assert len(chunks) >= 4
    page1_chunks = [c for c in chunks if c.page_number == 1]
    page2_chunks = [c for c in chunks if c.page_number == 2]
    assert page1_chunks and page2_chunks
    assert all("Page two" not in c.content for c in page1_chunks)
    assert all("Page one" not in c.content for c in page2_chunks)
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))
