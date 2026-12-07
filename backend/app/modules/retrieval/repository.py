"""Tenant-isolated SQL repository for pgvector similarity and PostgreSQL FTS."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import bind_tenant_rls


@dataclass(frozen=True)
class RawCandidateChunk:
    chunk_id: UUID
    document_id: UUID
    document_name: str
    page_number: int
    chunk_index: int
    content: str
    token_count: int
    score: float


class RetrievalRepository:
    """Executes tenant-scoped dense vector and sparse FTS queries."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def vector_search(
        self,
        *,
        organization_id: UUID,
        query_embedding: list[float],
        limit: int = 12,
    ) -> list[RawCandidateChunk]:
        await bind_tenant_rls(self.session, organization_id)
        vector_literal = "[" + ",".join(f"{v:.8f}" for v in query_embedding) + "]"

        sql = text(
            """
            SELECT
                c.id AS chunk_id,
                c.document_id AS document_id,
                c.document_name AS document_name,
                c.page_number AS page_number,
                c.chunk_index AS chunk_index,
                c.content AS content,
                c.token_count AS token_count,
                GREATEST(0.0, 1.0 - (c.embedding <=> CAST(:qvec AS vector))) AS score
            FROM document_chunks c
            INNER JOIN documents d
                ON d.id = c.document_id
               AND d.organization_id = c.organization_id
            WHERE c.organization_id = :org_id
              AND d.organization_id = :org_id
              AND d.status = 'indexed'
            ORDER BY c.embedding <=> CAST(:qvec AS vector) ASC
            LIMIT :limit
            """
        )
        rows = (
            await self.session.execute(
                sql,
                {
                    "org_id": organization_id,
                    "qvec": vector_literal,
                    "limit": limit,
                },
            )
        ).mappings()
        return [
            RawCandidateChunk(
                chunk_id=row["chunk_id"],
                document_id=row["document_id"],
                document_name=row["document_name"],
                page_number=int(row["page_number"]),
                chunk_index=int(row["chunk_index"]),
                content=row["content"],
                token_count=int(row["token_count"]),
                score=float(row["score"]),
            )
            for row in rows
        ]

    async def full_text_search(
        self,
        *,
        organization_id: UUID,
        query_text: str,
        limit: int = 12,
    ) -> list[RawCandidateChunk]:
        await bind_tenant_rls(self.session, organization_id)
        cleaned = query_text.strip()
        if not cleaned:
            return []

        sql = text(
            """
            SELECT
                c.id AS chunk_id,
                c.document_id AS document_id,
                c.document_name AS document_name,
                c.page_number AS page_number,
                c.chunk_index AS chunk_index,
                c.content AS content,
                c.token_count AS token_count,
                ts_rank_cd(c.search_tsv, websearch_to_tsquery('english', :qtext)) AS score
            FROM document_chunks c
            INNER JOIN documents d
                ON d.id = c.document_id
               AND d.organization_id = c.organization_id
            WHERE c.organization_id = :org_id
              AND d.organization_id = :org_id
              AND d.status = 'indexed'
              AND c.search_tsv @@ websearch_to_tsquery('english', :qtext)
            ORDER BY score DESC
            LIMIT :limit
            """
        )
        rows = (
            await self.session.execute(
                sql,
                {
                    "org_id": organization_id,
                    "qtext": cleaned,
                    "limit": limit,
                },
            )
        ).mappings()
        return [
            RawCandidateChunk(
                chunk_id=row["chunk_id"],
                document_id=row["document_id"],
                document_name=row["document_name"],
                page_number=int(row["page_number"]),
                chunk_index=int(row["chunk_index"]),
                content=row["content"],
                token_count=int(row["token_count"]),
                score=float(row["score"]),
            )
            for row in rows
        ]
