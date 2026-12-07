"""Unit tests for deterministic citation verification."""

from uuid import uuid4

from app.modules.ai.citation_validator import validate_citations
from app.modules.ai.schemas import CitationClaim
from app.modules.retrieval.schemas import RetrievedChunk


def test_citation_validator_keeps_valid_and_strips_fabricated_sources() -> None:
    chunks = [
        RetrievedChunk(
            chunk_id=uuid4(),
            document_id=uuid4(),
            document_name="Scholarship_Rules.pdf",
            page_number=4,
            chunk_index=0,
            content="Minimum GPA is 8.0 for Merit Scholarship.",
            token_count=8,
        )
    ]

    validated, had_unverified = validate_citations(
        claimed_sources=[
            CitationClaim(document_name="Scholarship_Rules.pdf", page_number=4),
            CitationClaim(document_name="Scholarship_Rules.pdf", page_number=4),  # duplicate
            CitationClaim(document_name="Hallucinated_Doc.pdf", page_number=99),  # fabricated
        ],
        retrieved_chunks=chunks,
    )

    assert had_unverified is True
    assert len(validated) == 1
    assert validated[0].document_name == "Scholarship_Rules.pdf"
    assert validated[0].page_number == 4
