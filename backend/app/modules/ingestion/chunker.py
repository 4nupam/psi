"""Page-aware text chunker that never loses or blurs page provenance."""

import re
from dataclasses import dataclass, field
from typing import Any

from app.modules.ingestion.extractor import ExtractedPage


@dataclass(frozen=True)
class PageChunk:
    """Chunk belonging strictly to one PDF page."""

    page_number: int
    chunk_index: int
    content: str
    token_count: int
    metadata: dict[str, Any] = field(default_factory=dict)


def _approx_token_count(text: str) -> int:
    return max(1, len(re.findall(r"\S+", text)))


class PageAwareChunker:
    """Splits extracted pages into overlapping chunks strictly within page boundaries."""

    def __init__(self, *, max_chars: int = 1200, overlap_chars: int = 180) -> None:
        if overlap_chars >= max_chars:
            raise ValueError("overlap_chars must be smaller than max_chars")
        self.max_chars = max_chars
        self.overlap_chars = overlap_chars

    def _split_page_text(self, text: str) -> list[str]:
        if len(text) <= self.max_chars:
            return [text]

        paragraphs = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
        units: list[str] = []
        for para in paragraphs:
            if len(para) <= self.max_chars:
                units.append(para)
            else:
                # Split oversized paragraphs on sentence boundaries, then hard wrap if needed
                sentences = re.split(r"(?<=[.!?])\s+", para)
                for sent in sentences:
                    if len(sent) <= self.max_chars:
                        units.append(sent)
                    else:
                        for i in range(0, len(sent), self.max_chars - self.overlap_chars):
                            units.append(sent[i : i + self.max_chars])

        chunks: list[str] = []
        current = ""
        for unit in units:
            candidate = f"{current}\n\n{unit}".strip() if current else unit
            if len(candidate) <= self.max_chars:
                current = candidate
            else:
                if current:
                    chunks.append(current)
                    overlap_tail = current[-self.overlap_chars :].lstrip()
                    # Align overlap to word boundary
                    space_idx = overlap_tail.find(" ")
                    if space_idx > 0 and len(overlap_tail) > 20:
                        overlap_tail = overlap_tail[space_idx + 1 :]
                    current = (
                        f"{overlap_tail}\n{unit}".strip()
                        if overlap_tail and len(overlap_tail) + len(unit) + 1 <= self.max_chars
                        else unit
                    )
                else:
                    chunks.append(unit[: self.max_chars])
                    current = ""
        if current:
            chunks.append(current)
        return chunks

    def chunk_pages(self, pages: list[ExtractedPage]) -> list[PageChunk]:
        """Produce ordered chunks while keeping every chunk tied to a single page_number."""
        results: list[PageChunk] = []
        global_chunk_idx = 0
        for page in pages:
            page_pieces = self._split_page_text(page.text)
            for local_idx, piece in enumerate(page_pieces):
                results.append(
                    PageChunk(
                        page_number=page.page_number,
                        chunk_index=global_chunk_idx,
                        content=piece,
                        token_count=_approx_token_count(piece),
                        metadata={
                            "page_number": page.page_number,
                            "page_chunk_index": local_idx,
                        },
                    )
                )
                global_chunk_idx += 1
        return results
