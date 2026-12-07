"""Hybrid retrieval service combining dense pgvector, sparse FTS, RRF, and deduplication."""

import re
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.modules.ingestion.embedder import EmbeddingProvider, get_embedding_provider
from app.modules.retrieval.repository import RawCandidateChunk, RetrievalRepository
from app.modules.retrieval.schemas import RetrievalResult, RetrievedChunk


def _tokenize_words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def _jaccard_similarity(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


class HybridRetrievalService:
    """Performs tenant-scoped vector + FTS retrieval fused with RRF and context budgeting."""

    def __init__(
        self,
        session: AsyncSession,
        *,
        embedder: EmbeddingProvider | None = None,
    ) -> None:
        self.session = session
        self.repo = RetrievalRepository(session)
        self.embedder = embedder or get_embedding_provider()
        self.settings = get_settings()

    async def retrieve(
        self,
        *,
        organization_id: UUID,
        queries: list[str],
        top_k: int | None = None,
        max_context_tokens: int = 2800,
    ) -> RetrievalResult:
        cleaned_queries = [q.strip() for q in queries if q.strip()]
        if not cleaned_queries:
            return RetrievalResult()

        k_final = top_k or self.settings.retrieval_top_k
        rrf_k = 60

        fused_scores: dict[UUID, float] = {}
        vec_scores: dict[UUID, float] = {}
        fts_scores: dict[UUID, float] = {}
        chunk_map: dict[UUID, RawCandidateChunk] = {}

        # Execute vector + FTS sequentially on the same AsyncSession (AsyncSession is not concurrent-safe)
        for query in cleaned_queries[:3]:
            q_vec = await self.embedder.embed_query(query)
            vec_hits = await self.repo.vector_search(
                organization_id=organization_id,
                query_embedding=q_vec,
                limit=max(12, k_final * 2),
            )
            fts_hits = await self.repo.full_text_search(
                organization_id=organization_id,
                query_text=query,
                limit=max(12, k_final * 2),
            )

            for rank, item in enumerate(vec_hits, start=1):
                chunk_map[item.chunk_id] = item
                vec_scores[item.chunk_id] = max(vec_scores.get(item.chunk_id, 0.0), item.score)
                fused_scores[item.chunk_id] = fused_scores.get(item.chunk_id, 0.0) + (
                    1.0 / (rrf_k + rank)
                )

            for rank, item in enumerate(fts_hits, start=1):
                chunk_map[item.chunk_id] = item
                fts_scores[item.chunk_id] = max(fts_scores.get(item.chunk_id, 0.0), item.score)
                fused_scores[item.chunk_id] = fused_scores.get(item.chunk_id, 0.0) + (
                    0.9 / (rrf_k + rank)
                )

        if not chunk_map:
            return RetrievalResult()

        # Sort by fused score + vector tie-breaker
        ranked_ids = sorted(
            chunk_map.keys(),
            key=lambda cid: (fused_scores[cid], vec_scores.get(cid, 0.0)),
            reverse=True,
        )

        # Deduplicate overlapping chunks and enforce context token budget
        selected: list[RetrievedChunk] = []
        selected_word_sets: list[tuple[UUID, int, set[str]]] = []
        total_tokens = 0

        for cid in ranked_ids:
            raw = chunk_map[cid]
            words = _tokenize_words(raw.content)
            is_dup = any(
                doc_id == raw.document_id
                and page == raw.page_number
                and _jaccard_similarity(words, prev_words) > 0.80
                for doc_id, page, prev_words in selected_word_sets
            )
            if is_dup:
                continue

            if selected and (total_tokens + raw.token_count > max_context_tokens):
                continue

            selected.append(
                RetrievedChunk(
                    chunk_id=raw.chunk_id,
                    document_id=raw.document_id,
                    document_name=raw.document_name,
                    page_number=raw.page_number,
                    chunk_index=raw.chunk_index,
                    content=raw.content,
                    token_count=raw.token_count,
                    vector_score=round(vec_scores.get(cid, 0.0), 4),
                    fts_score=round(fts_scores.get(cid, 0.0), 4),
                    hybrid_score=round(fused_scores.get(cid, 0.0), 4),
                )
            )
            selected_word_sets.append((raw.document_id, raw.page_number, words))
            total_tokens += raw.token_count
            if len(selected) >= k_final:
                break

        top_vec = max((c.vector_score for c in selected), default=0.0)
        top_fts = max((c.fts_score for c in selected), default=0.0)
        top_hyb = max((c.hybrid_score for c in selected), default=0.0)

        # Evidence relevance gate: requires vector similarity >= threshold OR non-trivial FTS match
        has_evidence = bool(selected) and (
            top_vec >= self.settings.retrieval_min_score or top_fts >= 0.05
        )
        return RetrievalResult(
            chunks=selected,
            has_relevant_evidence=has_evidence,
            top_vector_score=top_vec,
            top_hybrid_score=top_hyb,
        )
