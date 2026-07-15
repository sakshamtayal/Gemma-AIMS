"""Remote embedding adapter (HTTP API)."""

import json
from typing import List

import requests

from packages.rag.embedder.base import EmbedderAdapter
from packages.rag.errors import EmbeddingError


class RemoteEmbedderAdapter(EmbedderAdapter):
    def __init__(self, endpoint_url: str, dim: int = 768, api_key: str = "", timeout_s: float = 10.0):
        self._url = endpoint_url
        self._dim = dim
        self._headers = {"Content-Type": "application/json"}
        if api_key:
            self._headers["Authorization"] = f"Bearer {api_key}"
        self._timeout = timeout_s

    def embed(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        try:
            resp = requests.post(self._url, headers=self._headers,
                                 data=json.dumps({"input": texts}), timeout=self._timeout)
            resp.raise_for_status()
            data = resp.json()
            if "data" in data:
                return [item["embedding"] for item in data["data"]]
            if "embeddings" in data:
                return data["embeddings"]
            raise EmbeddingError(f"Unexpected schema: {list(data.keys())}")
        except requests.RequestException as exc:
            raise EmbeddingError(f"Remote request failed: {exc}") from exc

    def embedding_dim(self) -> int:
        return self._dim
