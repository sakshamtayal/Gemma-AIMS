"""Abstract embedder base class."""

from abc import ABC, abstractmethod
from typing import List


class EmbedderAdapter(ABC):
    @abstractmethod
    def embed(self, texts: List[str]) -> List[List[float]]: ...

    @abstractmethod
    def embedding_dim(self) -> int: ...
