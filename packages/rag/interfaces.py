"""Core RAG interfaces, data schemas, and abstract base classes."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Dict, List, Optional, Tuple


# ── Value objects ──────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class RetrievalChunk:
    """Deterministic retrieval result — exact-match legal chunk."""
    chunk_id: str
    source_collection: str
    parent_section_id: Optional[str]
    title: str
    content: str
    cross_references: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RAGQuery:
    """Structured query for the retrieval engine."""
    text: str
    jurisdiction: str = "IN"
    language: str = "en"
    max_results: int = 5


class RetrievalEngine(ABC):
    """Abstract retrieval engine — exact lookup + FTS fallback."""

    @abstractmethod
    async def match_exact_citation(self, citation_string: str) -> Optional[RetrievalChunk]:
        ...

    @abstractmethod
    async def retrieve_relevant_contexts(self, query: RAGQuery) -> List[RetrievalChunk]:
        ...


# ── Original interfaces (unchanged) ──────────────────────────────────────────

@dataclass(frozen=True)
class LegalChunk:
    """Atomic indexed unit with legal structural anchors."""
    chunk_id: str
    corpus_id: str
    corpus_version: str
    source_ref: str               # e.g. "IPC s.302"
    jurisdiction: str             # ISO 3166-2  e.g. "IN-DL"
    effective_from: date
    effective_until: Optional[date]   # None = still in force
    language: str                 # BCP-47  e.g. "en", "hi"
    text: str
    authority_class: str          # "statute" | "judgment" | "procedure" | "secondary"
    checksum: str                 # SHA-256 of canonical text


@dataclass(frozen=True)
class RetrievedCandidate:
    chunk: LegalChunk
    score: float                  # RRF-fused score [0, 1]
    retrieval_source: str         # "lexical" | "semantic" | "graph" | "fused"


@dataclass(frozen=True)
class CitationVerdict:
    chunk_id: str
    anchor_exists: bool
    authority_class_valid: bool
    effective_at_query_date: bool
    jurisdiction_matches: bool
    contradictions: List[str]
    verdict: str                  # "VERIFIED" | "STALE" | "INAPPLICABLE" | "CONTRADICTED"


@dataclass
class EvidenceBundle:
    """What the workflow layer receives from RAG."""
    query_id: str
    jurisdiction: str
    query_date: date
    candidates: List[RetrievedCandidate]
    citations: List[CitationVerdict]
    gaps: List[str]               # Topics with no verified authority found
    corpus_release_id: str
    retrieval_latency_ms: float


@dataclass(frozen=True)
class SourceMetadata:
    """Provenance record for an ingested document."""
    source_id: str
    issuer: str
    canonical_ref: str
    source_class: str             # "gazette" | "court" | "secondary"
    jurisdiction: str
    language: str
    effective_from: date
    effective_until: Optional[date]
    checksum: str
    license: str


@dataclass(frozen=True)
class CorpusVersion:
    """Immutable record of a signed corpus release."""
    corpus_id: str
    version: str
    release_id: str
    checksum: str
    chunk_count: int
    sources: Tuple[SourceMetadata, ...]


# ── Abstract adapters ──────────────────────────────────────────────────────────

class EmbedderAdapter(ABC):
    """Pluggable embedding backend."""

    @abstractmethod
    def embed(self, texts: List[str]) -> List[List[float]]:
        """Return embeddings of shape (len(texts), embedding_dim)."""

    @abstractmethod
    def embedding_dim(self) -> int:
        """Return the fixed output dimension."""


class VectorStoreAdapter(ABC):
    """Pluggable vector index backend."""

    @abstractmethod
    def upsert(
        self,
        chunk_id: str,
        embedding: List[float],
        metadata: Dict[str, Any],
    ) -> None: ...

    @abstractmethod
    def search(
        self,
        query_embedding: List[float],
        top_k: int,
        filters: Dict[str, Any],
    ) -> List[RetrievedCandidate]: ...

    @abstractmethod
    def delete(self, chunk_id: str) -> None: ...
