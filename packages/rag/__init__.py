"""NyayaBot RAG Reasoning Supply Chain.

Deterministic exact citation lookup, local hierarchical context assembly,
and offline-first legal search.
"""

from packages.rag.errors import (
    RAGException,
    CorpusActivationError,
    CitationResolutionError,
    QueryDecompositionError,
)
from packages.rag.interfaces import (
    RetrievalChunk,
    RAGQuery,
    RetrievalEngine,
)
from packages.rag.engine.exact_lookup import SQLiteRetrievalEngine

__all__ = [
    "RAGException",
    "CorpusActivationError",
    "CitationResolutionError",
    "QueryDecompositionError",
    "RetrievalChunk",
    "RAGQuery",
    "RetrievalEngine",
    "SQLiteRetrievalEngine",
]
