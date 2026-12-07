"""Integration tests for health, readiness, and migrated PostgreSQL + pgvector schema."""

import pytest
from httpx import AsyncClient
from sqlalchemy import text


@pytest.mark.asyncio
async def test_health_and_ready_endpoints(client: AsyncClient) -> None:
    root_resp = await client.get("/")
    assert root_resp.status_code == 200
    assert root_resp.json()["status"] == "ok"

    health_resp = await client.get("/health")
    assert health_resp.status_code == 200
    assert health_resp.json() == {"status": "ok"}

    ready_resp = await client.get("/ready")
    assert ready_resp.status_code == 200
    assert ready_resp.json() == {"status": "ready", "database": "ok", "pgvector": "ok"}


@pytest.mark.asyncio
async def test_schema_tables_and_rls_enabled(db_session) -> None:
    tables_res = await db_session.execute(
        text(
            "SELECT tablename, rowsecurity FROM pg_tables "
            "WHERE schemaname = 'public' ORDER BY tablename"
        )
    )
    rows = {r.tablename: r.rowsecurity for r in tables_res.fetchall()}
    expected_rls_true = {
        "assistants",
        "conversations",
        "document_chunks",
        "document_processing_jobs",
        "documents",
        "messages",
        "usage_logs",
    }
    for tbl in expected_rls_true:
        assert rows.get(tbl) is True, f"Expected RLS enabled on {tbl}"
    assert "organizations" in rows
    assert "users" in rows
