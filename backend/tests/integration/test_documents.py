"""Integration tests for PDF upload, quota limits, listing, deletion, and tenant isolation."""

from pathlib import Path

import pymupdf
import pytest
from httpx import AsyncClient

from app.core.config import get_settings


def _make_pdf(text: str, pages: int = 1) -> bytes:
    doc = pymupdf.open()
    for i in range(pages):
        page = doc.new_page()
        page.insert_text((72, 72), f"{text} — Page {i + 1}")
    data = doc.tobytes()
    doc.close()
    return data


async def _register_org(client: AsyncClient, org_name: str, email: str) -> str:
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": org_name,
            "full_name": "Org Admin",
            "email": email,
            "password": "StrongPassword123!",
        },
    )
    assert resp.status_code == 201
    return resp.json()["access_token"]


@pytest.mark.asyncio
async def test_document_upload_list_get_delete_and_limits(
    client: AsyncClient, clean_db, tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path))
    get_settings.cache_clear()

    token = await _register_org(client, "Limit Test Org", "admin@limit.org")
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Upload first PDF
    pdf1 = _make_pdf("Merit Scholarship Guidelines", pages=2)
    up_resp = await client.post(
        "/api/v1/documents/upload",
        headers=headers,
        files={"file": ("Scholarship_Rules.pdf", pdf1, "application/pdf")},
    )
    assert up_resp.status_code == 202
    payload = up_resp.json()
    doc_id = payload["document"]["id"]
    job_id = payload["job"]["id"]
    assert payload["document"]["status"] == "queued"
    assert payload["document"]["page_count"] == 2

    # 2. Duplicate SHA-256 rejected
    dup_resp = await client.post(
        "/api/v1/documents/upload",
        headers=headers,
        files={"file": ("Duplicate.pdf", pdf1, "application/pdf")},
    )
    assert dup_resp.status_code == 409
    assert dup_resp.json()["error"]["code"] == "DUPLICATE_DOCUMENT"

    # 3. Poll job status
    job_resp = await client.get(f"/api/v1/jobs/{job_id}", headers=headers)
    assert job_resp.status_code == 200
    assert job_resp.json()["status"] == "queued"

    # 4. Upload 9 more unique PDFs to reach the mandatory 10-document limit
    for idx in range(2, 11):
        resp = await client.post(
            "/api/v1/documents/upload",
            headers=headers,
            files={"file": (f"doc_{idx}.pdf", _make_pdf(f"Unique Doc {idx}"), "application/pdf")},
        )
        assert resp.status_code == 202

    # 5. 11th PDF must be rejected with DOCUMENT_LIMIT_EXCEEDED
    resp_11 = await client.post(
        "/api/v1/documents/upload",
        headers=headers,
        files={"file": ("doc_11.pdf", _make_pdf("Unique Doc 11"), "application/pdf")},
    )
    assert resp_11.status_code == 422
    assert resp_11.json()["error"]["code"] == "DOCUMENT_LIMIT_EXCEEDED"

    # 6. List documents shows total=10
    list_resp = await client.get("/api/v1/documents", headers=headers)
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] == 10
    assert list_resp.json()["max_documents"] == 10

    # 7. Delete one document -> allows uploading replacement within limit
    del_resp = await client.delete(f"/api/v1/documents/{doc_id}", headers=headers)
    assert del_resp.status_code == 200

    get_deleted = await client.get(f"/api/v1/documents/{doc_id}", headers=headers)
    assert get_deleted.status_code == 404

    replace_resp = await client.post(
        "/api/v1/documents/upload",
        headers=headers,
        files={"file": ("replacement.pdf", _make_pdf("Replacement Doc"), "application/pdf")},
    )
    assert replace_resp.status_code == 202

    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_cross_tenant_document_and_job_access_denied(
    client: AsyncClient, clean_db, tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path))
    get_settings.cache_clear()

    tok_a = await _register_org(client, "Org A", "a@orga.org")
    tok_b = await _register_org(client, "Org B", "b@orgb.org")

    up_a = await client.post(
        "/api/v1/documents/upload",
        headers={"Authorization": f"Bearer {tok_a}"},
        files={"file": ("a_secret.pdf", _make_pdf("Org A Secret Policy"), "application/pdf")},
    )
    assert up_a.status_code == 202
    doc_a_id = up_a.json()["document"]["id"]
    job_a_id = up_a.json()["job"]["id"]

    # Org B cannot list, view, delete Org A's doc or view Org A's job
    headers_b = {"Authorization": f"Bearer {tok_b}"}
    list_b = await client.get("/api/v1/documents", headers=headers_b)
    assert list_b.json()["total"] == 0

    assert (await client.get(f"/api/v1/documents/{doc_a_id}", headers=headers_b)).status_code == 404
    assert (await client.delete(f"/api/v1/documents/{doc_a_id}", headers=headers_b)).status_code == 404
    assert (await client.get(f"/api/v1/jobs/{job_a_id}", headers=headers_b)).status_code == 404

    get_settings.cache_clear()
