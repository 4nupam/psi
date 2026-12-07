"""Integration tests for tenant-isolated pgvector + FTS hybrid retrieval."""

from pathlib import Path

import pymupdf
import pytest
from httpx import AsyncClient

from app.core.config import get_settings
from app.core.db import get_session_factory
from app.modules.ingestion.processor import DocumentIngestionProcessor
from app.modules.retrieval.service import HybridRetrievalService
from app.worker import process_next_job


class SemanticStubEmbedder:
    """Deterministic keyword-axis embedder simulating semantic separation cleanly."""

    @staticmethod
    def _vec(text: str) -> list[float]:
        low = text.lower()
        vec = [0.01] * 384
        if "scholarship" in low or "gpa" in low:
            vec[0] = 0.95
        if "medical" in low or "dental" in low or "leave" in low:
            vec[1] = 0.95
        norm = sum(x * x for x in vec) ** 0.5
        return [x / norm for x in vec]

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]

    async def embed_query(self, query: str) -> list[float]:
        return self._vec(query)


def _pdf(text: str) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


@pytest.mark.asyncio
async def test_hybrid_retrieval_is_strictly_tenant_scoped(
    client: AsyncClient, clean_db, tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path))
    get_settings.cache_clear()

    reg_a = await client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Apex University",
            "full_name": "A Admin",
            "email": "admin@apex.edu",
            "password": "StrongPassword123!",
        },
    )
    reg_b = await client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "NovaCare Health",
            "full_name": "B Admin",
            "email": "admin@novacare.com",
            "password": "StrongPassword123!",
        },
    )
    org_a_id = reg_a.json()["organization"]["id"]
    org_b_id = reg_b.json()["organization"]["id"]

    await client.post(
        "/api/v1/documents/upload",
        headers={"Authorization": f"Bearer {reg_a.json()['access_token']}"},
        files={
            "file": (
                "Scholarship_Rules.pdf",
                _pdf("Apex Merit Scholarship requires minimum GPA 8.0 and 2nd year."),
                "application/pdf",
            )
        },
    )
    await client.post(
        "/api/v1/documents/upload",
        headers={"Authorization": f"Bearer {reg_b.json()['access_token']}"},
        files={
            "file": (
                "NovaCare_Benefits.pdf",
                _pdf("NovaCare employees receive dental and medical leave reimbursement."),
                "application/pdf",
            )
        },
    )

    embedder = SemanticStubEmbedder()
    proc = DocumentIngestionProcessor(embedder=embedder)
    assert await process_next_job(proc) is True
    assert await process_next_job(proc) is True

    from uuid import UUID

    factory = get_session_factory()
    async with factory() as session:
        svc = HybridRetrievalService(session, embedder=embedder)
        res_a = await svc.retrieve(
            organization_id=UUID(org_a_id),
            queries=["medical dental leave reimbursement"],
        )
        # Org A must NEVER retrieve NovaCare's chunks even when querying NovaCare keywords
        assert all(c.document_name == "Scholarship_Rules.pdf" for c in res_a.chunks)
        assert not any("NovaCare" in c.content for c in res_a.chunks)

        res_b = await svc.retrieve(
            organization_id=UUID(org_b_id),
            queries=["dental medical leave"],
        )
        assert len(res_b.chunks) == 1
        assert res_b.chunks[0].document_name == "NovaCare_Benefits.pdf"

    get_settings.cache_clear()
