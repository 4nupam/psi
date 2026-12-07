"""Mandatory cross-tenant isolation integration tests across two organizations."""

from pathlib import Path
from typing import TypeVar

import pymupdf
import pytest
from httpx import AsyncClient
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.rate_limit import public_ask_rate_limiter
from app.modules.ai.llm_provider import LLMResponseUsage
from app.modules.ai.schemas import (
    CitationClaim,
    GroundedAnswerDraft,
    QueryAnalysis,
)
from app.modules.ingestion.processor import DocumentIngestionProcessor
from app.worker import process_next_job

SchemaT = TypeVar("SchemaT", bound=BaseModel)


class IsolationStubLLM:
    async def generate_structured(
        self, *, system_instruction: str, prompt: str, response_schema: type[SchemaT]
    ) -> tuple[SchemaT, LLMResponseUsage]:
        usage = LLMResponseUsage(prompt_tokens=50, completion_tokens=20)
        if response_schema is QueryAnalysis:
            return (
                QueryAnalysis(
                    question_type="direct_info",
                    requires_structured_decisions=False,
                    extracted_facts=[],
                    search_queries=[prompt.replace("Visitor Question:\n", "").strip()],
                ),
                usage,
            )  # type: ignore[return-value]
        return (
            GroundedAnswerDraft(
                answer="Based on the organization's policy document.",
                cited_sources=[
                    CitationClaim(document_name="Apex_Confidential.pdf", page_number=1)
                ],
                supported_by_evidence=True,
            ),
            usage,
        )  # type: ignore[return-value]


class IsolationStubEmbedder:
    @staticmethod
    def _vec(text: str) -> list[float]:
        low = text.lower()
        vec = [0.0] * 384
        if "merit" in low or "apex" in low or "scholarship" in low:
            vec[0] = 1.0
        elif "nova" in low or "health" in low or "insurance" in low:
            vec[1] = 1.0
        else:
            vec[2] = 1.0
        return vec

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
async def test_two_organizations_full_tenant_isolation(
    client: AsyncClient, clean_db, tmp_path: Path, monkeypatch
) -> None:
    await public_ask_rate_limiter.reset()
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path))
    get_settings.cache_clear()

    stub_llm = IsolationStubLLM()
    stub_embedder = IsolationStubEmbedder()
    monkeypatch.setattr("app.modules.ai.orchestrator.get_llm_provider", lambda: stub_llm)
    monkeypatch.setattr(
        "app.modules.retrieval.service.get_embedding_provider", lambda: stub_embedder
    )

    # 1. Create Organization A (Apex) and Organization B (NovaCare)
    reg_a = await client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Apex University",
            "full_name": "Apex Admin",
            "email": "admin@apex.edu",
            "password": "StrongPassword123!",
        },
    )
    reg_b = await client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "NovaCare Health",
            "full_name": "Nova Admin",
            "email": "admin@novacare.com",
            "password": "StrongPassword123!",
        },
    )
    headers_a = {"Authorization": f"Bearer {reg_a.json()['access_token']}"}
    headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}

    # 2. Each org uploads its own PDF and indexes it
    doc_a = await client.post(
        "/api/v1/documents/upload",
        headers=headers_a,
        files={
            "file": (
                "Apex_Confidential.pdf",
                _pdf("Apex Merit Scholarship requires GPA 8.0 and 2nd year."),
                "application/pdf",
            )
        },
    )
    doc_b = await client.post(
        "/api/v1/documents/upload",
        headers=headers_b,
        files={
            "file": (
                "NovaCare_Benefits.pdf",
                _pdf("NovaCare Health insurance covers dental up to $2000."),
                "application/pdf",
            )
        },
    )
    assert doc_a.status_code == 202 and doc_b.status_code == 202
    doc_a_id = doc_a.json()["document"]["id"]
    doc_b_id = doc_b.json()["document"]["id"]

    proc = DocumentIngestionProcessor(embedder=stub_embedder)
    assert await process_next_job(proc) is True
    assert await process_next_job(proc) is True

    # 3. Create separate assistants for Org A and Org B
    ast_a = (
        await client.post(
            "/api/v1/assistants",
            headers=headers_a,
            json={"name": "Apex Bot"},
        )
    ).json()
    ast_b = (
        await client.post(
            "/api/v1/assistants",
            headers=headers_b,
            json={"name": "Nova Bot"},
        )
    ).json()
    token_a = ast_a["assistant_url"].split("/assistant/")[-1]
    token_b = ast_b["assistant_url"].split("/assistant/")[-1]
    assert token_a != token_b

    # 4. Cross-tenant admin API isolation
    assert (await client.get(f"/api/v1/documents/{doc_b_id}", headers=headers_a)).status_code == 404
    assert (await client.delete(f"/api/v1/documents/{doc_a_id}", headers=headers_b)).status_code == 404
    assert (await client.get(f"/api/v1/assistants/{ast_b['id']}", headers=headers_a)).status_code == 404
    assert (await client.get(f"/api/v1/assistants/{ast_a['id']}/embed", headers=headers_b)).status_code == 404

    # 5. Assistant token cannot access admin dashboard or documents
    assert (
        await client.get("/api/v1/dashboard", headers={"Authorization": f"Bearer {token_a}"})
    ).status_code == 403
    assert (
        await client.get("/api/v1/documents", headers={"Authorization": f"Bearer {token_b}"})
    ).status_code == 403

    # 6. Asking NovaCare's assistant about Apex's confidential scholarship returns insufficient_information
    cross_q = await client.post(
        f"/api/v1/public/assistants/{token_b}/ask",
        json={"question": "What is the Apex Merit Scholarship GPA requirement?"},
    )
    assert cross_q.status_code == 200
    assert cross_q.json()["answer_status"] == "insufficient_information"
    assert cross_q.json()["citations"] == []

    # 7. Asking Apex's assistant about Apex's scholarship cites ONLY Apex_Confidential.pdf
    session_id = "visitor-session-persistence-check"
    own_q = await client.post(
        f"/api/v1/public/assistants/{token_a}/ask",
        json={
            "question": "What is the Apex Merit Scholarship GPA requirement?",
            "visitor_session_id": session_id,
        },
    )
    assert own_q.status_code == 200
    assert own_q.json()["answer_status"] == "answered"
    assert own_q.json()["citations"][0]["document_name"] == "Apex_Confidential.pdf"

    # 7b. Chat history persists for token_a + session_id, and is isolated from token_b
    hist_a = await client.get(
        f"/api/v1/public/assistants/{token_a}/history",
        params={"visitor_session_id": session_id},
    )
    assert hist_a.status_code == 200
    assert len(hist_a.json()["messages"]) == 2
    assert hist_a.json()["messages"][0]["role"] == "user"
    assert hist_a.json()["messages"][1]["role"] == "assistant"
    assert hist_a.json()["messages"][1]["citations"][0]["document_name"] == "Apex_Confidential.pdf"

    hist_b = await client.get(
        f"/api/v1/public/assistants/{token_b}/history",
        params={"visitor_session_id": session_id},
    )
    assert hist_b.status_code == 200
    assert hist_b.json()["messages"] == []

    # 8. Usage logs remain isolated per organization and include assistant_name
    usage_a = (await client.get("/api/v1/usage", headers=headers_a)).json()
    usage_b = (await client.get("/api/v1/usage", headers=headers_b)).json()
    assert usage_a["total_asked"] == 1
    assert usage_a["answered"] == 1
    assert usage_a["recent_logs"][0]["assistant_name"] == "Apex Bot"
    assert usage_b["total_asked"] == 1
    assert usage_b["insufficient_information"] == 1
    assert usage_b["recent_logs"][0]["assistant_name"] == "Nova Bot"

    get_settings.cache_clear()
