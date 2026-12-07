"""Integration tests for durable background worker ingestion and failure isolation."""

from pathlib import Path
from uuid import UUID

import pymupdf
import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import get_session_factory
from app.db.models import DocumentChunk
from app.modules.ingestion.processor import DocumentIngestionProcessor
from app.worker import process_next_job


class DeterministicTestEmbedder:
    """Fast 384-d deterministic embedder for isolated ingestion pipeline tests."""

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for idx, text in enumerate(texts):
            vec = [0.0] * 384
            vec[0] = 1.0
            vec[1] = (len(text) % 100) / 100.0
            vec[2] = ((idx + 1) % 50) / 50.0
            vectors.append(vec)
        return vectors

    async def embed_query(self, query: str) -> list[float]:
        vec = [0.0] * 384
        vec[0] = 1.0
        return vec


def _make_text_pdf() -> bytes:
    doc = pymupdf.open()
    p1 = doc.new_page()
    p1.insert_text((72, 72), "Page 1: Overview of Apex University Merit Scholarship.")
    p2 = doc.new_page()
    p2.insert_text(
        (72, 72),
        "Page 2: Applicants must be in 2nd or 3rd year with GPA >= 8.0 and no sports scholarship.",
    )
    data = doc.tobytes()
    doc.close()
    return data


def _make_blank_pdf() -> bytes:
    doc = pymupdf.open()
    doc.new_page()  # No text layer (simulates scanned/image-only PDF)
    data = doc.tobytes()
    doc.close()
    return data


@pytest.mark.asyncio
async def test_worker_processes_pdf_into_indexed_page_chunks(
    client: AsyncClient, clean_db, tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path))
    get_settings.cache_clear()

    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Worker Org",
            "full_name": "Worker Admin",
            "email": "worker@org.edu",
            "password": "StrongPassword123!",
        },
    )
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    up = await client.post(
        "/api/v1/documents/upload",
        headers=headers,
        files={"file": ("Scholarship_Rules.pdf", _make_text_pdf(), "application/pdf")},
    )
    assert up.status_code == 202
    doc_id = up.json()["document"]["id"]
    job_id = up.json()["job"]["id"]

    processor = DocumentIngestionProcessor(embedder=DeterministicTestEmbedder())
    did_work = await process_next_job(processor)
    assert did_work is True

    # Verify job succeeded and document is indexed
    job_resp = await client.get(f"/api/v1/jobs/{job_id}", headers=headers)
    assert job_resp.json()["status"] == "succeeded"
    assert job_resp.json()["progress_pct"] == 100

    doc_resp = await client.get(f"/api/v1/documents/{doc_id}", headers=headers)
    assert doc_resp.json()["status"] == "indexed"

    # Verify chunks in PostgreSQL preserve document_name and page_number
    factory = get_session_factory()
    async with factory() as session:
        chunks = (
            await session.execute(
                select(DocumentChunk)
                .where(DocumentChunk.document_id == UUID(doc_id))
                .order_by(DocumentChunk.chunk_index.asc())
            )
        ).scalars().all()
        assert len(chunks) == 2
        assert chunks[0].document_name == "Scholarship_Rules.pdf"
        assert chunks[0].page_number == 1
        assert chunks[1].page_number == 2
        assert "GPA >= 8.0" in chunks[1].content

    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_failed_pdf_leaves_zero_searchable_chunks(
    client: AsyncClient, clean_db, tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path))
    get_settings.cache_clear()

    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Fail Org",
            "full_name": "Fail Admin",
            "email": "fail@org.edu",
            "password": "StrongPassword123!",
        },
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    up = await client.post(
        "/api/v1/documents/upload",
        headers=headers,
        files={"file": ("blank_scan.pdf", _make_blank_pdf(), "application/pdf")},
    )
    assert up.status_code == 202
    doc_id = up.json()["document"]["id"]
    job_id = up.json()["job"]["id"]

    processor = DocumentIngestionProcessor(embedder=DeterministicTestEmbedder())
    assert await process_next_job(processor) is True

    doc_resp = await client.get(f"/api/v1/documents/{doc_id}", headers=headers)
    assert doc_resp.json()["status"] == "failed"
    assert "No extractable text" in doc_resp.json()["error_message"]

    job_resp = await client.get(f"/api/v1/jobs/{job_id}", headers=headers)
    assert job_resp.json()["status"] == "failed"

    factory = get_session_factory()
    async with factory() as session:
        chunks = (
            await session.execute(
                select(DocumentChunk).where(DocumentChunk.document_id == UUID(doc_id))
            )
        ).scalars().all()
        assert chunks == []

    get_settings.cache_clear()
