"""Schemas for tenant-scoped hybrid retrieval results."""

from uuid import UUID

from pydantic import BaseModel, Field


class RetrievedChunk(BaseModel):
    """Retrieved document chunk with strict document/page provenance and scores."""

    chunk_id: UUID
    document_id: UUID
    document_name: str
    page_number: int
    chunk_index: int
    content: str
    token_count: int
    vector_score: float = 0.0
    fts_score: float = 0.0
    hybrid_score: float = 0.0


class RetrievalResult(BaseModel):
    """Output of hybrid retrieval including evidence sufficiency signal."""

    chunks: list[RetrievedChunk] = Field(default_factory=list)
    has_relevant_evidence: bool = False
    top_vector_score: float = 0.0
    top_hybrid_score: float = 0.0
