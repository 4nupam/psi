"""Deterministic citation validator ensuring zero fabricated document/page references."""

from app.modules.ai.schemas import CitationClaim
from app.modules.decision_engine.schemas import CitationRef
from app.modules.retrieval.schemas import RetrievedChunk


def validate_citations(
    *,
    claimed_sources: list[CitationClaim],
    retrieved_chunks: list[RetrievedChunk],
) -> tuple[list[CitationRef], bool]:
    """Cross-check LLM citations against retrieved chunks.

    Returns:
        (validated_citations, had_unverified_claims)
    """
    chunk_lookup: dict[tuple[str, int], RetrievedChunk] = {}
    for chunk in retrieved_chunks:
        key = (chunk.document_name.strip().lower(), chunk.page_number)
        if key not in chunk_lookup:
            chunk_lookup[key] = chunk

    validated: list[CitationRef] = []
    seen: set[tuple[str, int]] = set()
    had_unverified = False

    for claim in claimed_sources:
        key = (claim.document_name.strip().lower(), claim.page_number)
        matched = chunk_lookup.get(key)
        if matched is None:
            had_unverified = True
            continue
        dedup_key = (matched.document_name, matched.page_number)
        if dedup_key in seen:
            continue
        seen.add(dedup_key)
        validated.append(
            CitationRef(
                document_id=matched.document_id,
                document_name=matched.document_name,
                page_number=matched.page_number,
                snippet=matched.content[:240],
            )
        )

    return validated, had_unverified
