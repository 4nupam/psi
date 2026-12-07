"""Embedding provider abstraction and SentenceTransformers implementation."""

import asyncio
import logging
from functools import lru_cache
from typing import Protocol

from app.core.config import get_settings

logger = logging.getLogger("app.ingestion.embedder")

BGE_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


class EmbeddingProvider(Protocol):
    """Interface for text embedding models."""

    async def embed_documents(self, texts: list[str]) -> list[list[float]]: ...
    async def embed_query(self, query: str) -> list[float]: ...


class SentenceTransformerEmbedder:
    """Local SentenceTransformers embedder (default: BAAI/bge-small-en-v1.5, 384-d)."""

    def __init__(self, model_name: str) -> None:
        self.model_name = model_name
        self._model = None

    def _load_model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            logger.info("Loading embedding model %s", self.model_name)
            self._model = SentenceTransformer(self.model_name)
        return self._model

    def _encode_sync(self, texts: list[str]) -> list[list[float]]:
        model = self._load_model()
        vectors = model.encode(
            texts,
            batch_size=32,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return [vec.tolist() for vec in vectors]

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        return await asyncio.to_thread(self._encode_sync, texts)

    async def embed_query(self, query: str) -> list[float]:
        prefixed = (
            f"{BGE_QUERY_PREFIX}{query}"
            if "bge" in self.model_name.lower()
            else query
        )
        vectors = await asyncio.to_thread(self._encode_sync, [prefixed])
        return vectors[0]


@lru_cache(maxsize=1)
def get_embedding_provider() -> SentenceTransformerEmbedder:
    """Return cached singleton SentenceTransformer embedder."""
    settings = get_settings()
    return SentenceTransformerEmbedder(settings.embedding_model_name)
