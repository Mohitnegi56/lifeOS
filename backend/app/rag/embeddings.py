from collections.abc import Sequence
from functools import lru_cache

from fastembed import TextEmbedding

from app.config import settings
from app.models.document_chunk import EMBEDDING_DIMENSIONS


@lru_cache(maxsize=1)
def _model() -> TextEmbedding:
    return TextEmbedding(model_name=settings.EMBEDDING_MODEL)


def embed_texts(texts: Sequence[str]) -> list[list[float]]:
    if not texts:
        return []
    vectors = [
        vector.tolist()
        for vector in _model().embed(list(texts), batch_size=32)
    ]
    if len(vectors) != len(texts) or any(
        len(vector) != EMBEDDING_DIMENSIONS for vector in vectors
    ):
        raise RuntimeError(
            f"Embedding model must return {EMBEDDING_DIMENSIONS}-dimension vectors."
        )
    return vectors