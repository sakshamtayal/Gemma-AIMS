"""RAG exception hierarchy."""


class RAGException(Exception):
    """Base for all RAG errors."""


class CorpusActivationError(RAGException):
    """Corpus version could not be activated or verified."""


class CorpusNotFoundError(RAGException):
    """Requested corpus version does not exist or is not signed."""


class CitationResolutionError(RAGException):
    """Citation anchor could not be resolved to a section."""


class QueryDecompositionError(RAGException):
    """Query could not be decomposed into legal structure."""


class ChunkingError(RAGException):
    """Legal structure could not be extracted from source."""


class EmbeddingError(RAGException):
    """Embedding model failed or returned wrong dimension."""


class VectorStoreError(RAGException):
    """Vector store read/write failure."""


class RetrievalError(RAGException):
    """No candidates returned within configured latency budget."""


class IngestionError(RAGException):
    """Source failed the editorial quality gate."""
