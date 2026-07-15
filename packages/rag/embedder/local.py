"""Local offline embedding adapter with deterministic stub fallback."""

import hashlib
import math
from typing import List

from packages.rag.embedder.base import EmbedderAdapter
from packages.rag.errors import EmbeddingError


def _stub_embed(text: str, dim: int) -> List[float]:
    digest = hashlib.sha256(text.encode()).digest()
    floats = [(digest[i % len(digest)] / 255.0) * 2 - 1.0 for i in range(dim)]
    norm = math.sqrt(sum(x * x for x in floats)) or 1.0
    return [x / norm for x in floats]


class LocalEmbedderAdapter(EmbedderAdapter):
    def __init__(self, model_path: str = "all-MiniLM-L6-v2", dim: int = 384):
        self._dim = dim
        self._model = None
        try:
            from sentence_transformers import SentenceTransformer  # type: ignore
            self._model = SentenceTransformer(model_path)
            self._dim = self._model.encode(["test"]).shape[1]
        except ImportError:
            pass

    def embed(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        if self._model is not None:
            try:
                return [v.tolist() for v in self._model.encode(texts, convert_to_numpy=True)]
            except Exception as exc:
                raise EmbeddingError(f"encode failed: {exc}") from exc
        return [_stub_embed(t, self._dim) for t in texts]

    def embedding_dim(self) -> int:
        return self._dim
