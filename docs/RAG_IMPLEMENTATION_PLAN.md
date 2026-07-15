# RAG Implementation Plan — `packages/rag`

> **Status:** Planning | **Depends on:** `packages/domain`, `packages/database`, stdlib + allowed libs  
> **Must NOT import:** `packages/ai`, `packages/shieldai`, `packages/workflow`

---

## 1. Purpose

`packages/rag` is the **signed, versioned evidence supply chain** for NyayaBot. It transforms
approved legal corpora into a hybrid retrieval layer (lexical + semantic + graph) that returns
structured, time-anchored, jurisdiction-filtered `EvidenceBundle` objects. It does **not** decide
case strategy; it supplies verified authority to the workflow layer.

---

## 2. Package Structure

```
packages/rag/
├── __init__.py                  # Public exports
├── errors.py                    # Exception hierarchy
├── interfaces.py                # Abstract base classes + data schemas
├── config.py                    # RagConfig dataclass (all tuneable params)
├── chunker.py                   # Legal-structure-aware chunker
├── embedder/
│   ├── __init__.py
│   ├── base.py                  # EmbedderAdapter ABC
│   ├── local.py                 # SentenceTransformers (offline-first)
│   └── remote.py                # Remote embedding API adapter
├── store/
│   ├── __init__.py
│   ├── base.py                  # VectorStoreAdapter ABC
│   ├── faiss_store.py           # FAISS local store
│   └── pgvector_store.py        # pgvector via psycopg2
├── retriever.py                 # Hybrid retrieval pipeline (FTS + vector + graph)
├── reranker.py                  # Reciprocal-rank fusion + cross-encoder rerank
├── citation.py                  # Anchor resolution, effective-date + jurisdiction checks
├── ingestion/
│   ├── __init__.py
│   ├── pipeline.py              # Ingestion orchestrator
│   ├── parser.py                # PDF/HTML/plain-text parser + OCR adapter
│   └── quality_gate.py          # Editorial quality check before indexing
├── corpus.py                    # CorpusVersion registry and signed-pack validation
└── tests/
    ├── __init__.py
    ├── test_errors.py
    ├── test_config.py
    ├── test_chunker.py
    ├── test_embedder.py
    ├── test_store.py
    ├── test_retriever.py
    ├── test_reranker.py
    ├── test_citation.py
    ├── test_corpus.py
    ├── test_ingestion.py
    └── test_boundary.py         # AST import boundary check
```

---

## 3. Error Hierarchy (`errors.py`)

```python
class RagException(Exception):
    """Base for all RAG errors."""

class CorpusNotFoundError(RagException):
    """Requested corpus version does not exist or is not signed."""

class ChunkingError(RagException):
    """Legal structure could not be extracted from source."""

class EmbeddingError(RagException):
    """Embedding model failed or returned wrong dimension."""

class VectorStoreError(RagException):
    """Vector store read/write failure."""

class RetrievalError(RagException):
    """No candidates returned within configured latency budget."""

class CitationError(RagException):
    """Anchor resolution, effective-date, or jurisdiction check failed."""

class IngestionError(RagException):
    """Source failed the editorial quality gate."""
```

---

## 4. Configuration (`config.py`)

```python
from dataclasses import dataclass, field
from typing import List, Optional

@dataclass
class RagConfig:
    # Chunking
    chunk_size_tokens: int = 512
    chunk_overlap_tokens: int = 64
    min_chunk_tokens: int = 32

    # Embedding
    embedder_type: str = "local"               # "local" | "remote"
    local_model_path: str = "models/legal-embed-v1"
    embedding_dim: int = 768
    embedding_batch_size: int = 32

    # Vector store
    store_type: str = "faiss"                  # "faiss" | "pgvector"
    faiss_index_path: str = "data/rag/faiss.index"
    pgvector_dsn: Optional[str] = None

    # Retrieval
    top_k_lexical: int = 20
    top_k_semantic: int = 20
    top_k_graph: int = 10
    top_k_final: int = 5
    rerank_threshold: float = 0.3

    # Citation
    citation_effective_date_check: bool = True
    citation_jurisdiction_check: bool = True

    # Performance budgets (ms)
    retrieval_timeout_ms: float = 3000.0
    citation_timeout_ms: float = 500.0
```

---

## 5. Core Interfaces (`interfaces.py`)

```python
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from datetime import date


@dataclass(frozen=True)
class LegalChunk:
    """Atomic indexed unit with legal structural anchors."""
    chunk_id: str
    corpus_id: str
    corpus_version: str
    source_ref: str                 # e.g. "IPC s.302"
    jurisdiction: str               # ISO 3166-2
    effective_from: date
    effective_until: Optional[date]  # None = still in force
    language: str                   # BCP-47
    text: str
    authority_class: str            # "statute" | "judgment" | "procedure" | "secondary"
    checksum: str                   # SHA-256 of canonical text


@dataclass(frozen=True)
class RetrievedCandidate:
    chunk: LegalChunk
    score: float                    # RRF-fused score [0, 1]
    retrieval_source: str           # "lexical" | "semantic" | "graph" | "fused"


@dataclass(frozen=True)
class CitationVerdict:
    chunk_id: str
    anchor_exists: bool
    authority_class_valid: bool
    effective_at_query_date: bool
    jurisdiction_matches: bool
    contradictions: List[str]
    verdict: str                    # "VERIFIED" | "STALE" | "INAPPLICABLE" | "CONTRADICTED"


@dataclass
class EvidenceBundle:
    """What the workflow layer receives from RAG."""
    query_id: str
    jurisdiction: str
    query_date: date
    candidates: List[RetrievedCandidate]
    citations: List[CitationVerdict]
    gaps: List[str]                  # Topics with no verified authority found
    corpus_release_id: str
    retrieval_latency_ms: float


class EmbedderAdapter(ABC):
    @abstractmethod
    def embed(self, texts: List[str]) -> List[List[float]]:
        """Return embeddings of shape (len(texts), embedding_dim)."""

    @abstractmethod
    def embedding_dim(self) -> int: ...


class VectorStoreAdapter(ABC):
    @abstractmethod
    def upsert(self, chunk_id: str, embedding: List[float], metadata: Dict[str, Any]) -> None: ...

    @abstractmethod
    def search(self, query_embedding: List[float], top_k: int, filters: Dict[str, Any]) -> List[RetrievedCandidate]: ...

    @abstractmethod
    def delete(self, chunk_id: str) -> None: ...
```

---

## 6. Retrieval Pipeline

```mermaid
flowchart TD
    Q[Query + jurisdiction + date] --> PRE[Pre-filter: jurisdiction + effective-date]
    PRE --> LEX[FTS lexical search]
    PRE --> SEM[Semantic vector search]
    PRE --> GRA[Authority graph traversal]
    LEX --> RRF[Reciprocal-Rank Fusion]
    SEM --> RRF
    GRA --> RRF
    RRF --> RNK[Cross-encoder rerank]
    RNK --> CTX[Context window assembly\nparent expansion + dedup]
    CTX --> CIT[Citation verification]
    CIT --> EVB[EvidenceBundle]
```

### `retriever.py` — key signature

```python
class HybridRetriever:
    def __init__(
        self,
        embedder: EmbedderAdapter,
        store: VectorStoreAdapter,
        config: RagConfig,
    ): ...

    async def retrieve(
        self,
        query: str,
        jurisdiction: str,
        query_date: date,
        top_k: Optional[int] = None,
    ) -> List[RetrievedCandidate]:
        """
        1. Embed query (offline if local embedder).
        2. Run lexical FTS against database full-text index.
        3. Run semantic search against vector store.
        4. Run graph traversal for cited/parent statutes.
        5. RRF-fuse all three candidate lists.
        6. Return top_k fused candidates.
        """
```

### `citation.py` — key signature

```python
class CitationService:
    def verify(
        self,
        candidates: List[RetrievedCandidate],
        jurisdiction: str,
        query_date: date,
    ) -> List[CitationVerdict]:
        """
        For each candidate:
        - Check anchor exists in corpus registry (CorpusVersion).
        - Check authority_class is controlling for jurisdiction.
        - Check effective_from <= query_date <= effective_until.
        - Check graph for contradictions (overruled, repealed edges).
        Returns sorted verdicts; stale/contradicted items flagged but not dropped
        (caller decides exclusion policy).
        """
```

---

## 7. Integration Contract with `packages/ai`

RAG does **not** call `packages/ai`. The workflow layer assembles the context:

```python
# In packages/workflow (future):
bundle: EvidenceBundle = await retriever.retrieve(query, jurisdiction, date)

# Workflow formats bundle into action_context string:
action_context = format_evidence_bundle(bundle)   # plain text / structured

request = AIRequest(
    case_id=case_id,
    action_context=action_context,
    system_instruction="synthesizer",
    ...
)
response: AIResponse = await engine.complete_from_request(request, builder)
```

---

## 8. Chunking Strategy (`chunker.py`)

```python
class LegalChunker:
    """
    Hierarchy-aware chunker for Indian legal documents.

    Priority order (never split mid-unit if avoidable):
      Act -> Part -> Chapter -> Section -> Subsection -> Proviso -> Explanation -> Schedule

    Fallback: fixed-size with overlap when structure cannot be detected.

    Language handling:
      - Detects Hindi/Devanagari (splits on Devanagari punctuation '।').
      - Default: sentence-boundary split with tiktoken approximation.
    """
    def chunk(self, text: str, source_ref: str, language: str) -> List[str]: ...
```

---

## 9. Offline-First Design

| Condition | Behaviour |
|-----------|-----------|
| `embedder_type = "local"` | All embeddings computed via SentenceTransformers; no outbound network call |
| `store_type = "faiss"` | All vector search local; no DB required |
| Both local | Full retrieval pipeline runs with zero network I/O |
| FTS | Runs against SQLite or PostgreSQL via `packages/database` — no external service |
| Graph traversal | In-memory adjacency from corpus registry; optionally persisted to DB |

---

## 10. Ingestion Pipeline (`ingestion/pipeline.py`)

```python
class IngestionPipeline:
    def ingest(self, source_path: str, metadata: SourceMetadata) -> CorpusVersion:
        """
        1. Parse (PDF/HTML/plain-text via parser.py).
        2. Extract legal structure (headings, sections, subsections).
        3. Quality gate: reject if checksum mismatch or below min word count.
        4. Chunk via LegalChunker.
        5. Embed chunks via EmbedderAdapter.
        6. Upsert chunks into VectorStoreAdapter.
        7. Update FTS index (via packages/database).
        8. Register CorpusVersion with signed manifest.
        9. Return immutable CorpusVersion.
        """
```

---

## 11. Test Plan

| File | What it tests |
|------|---------------|
| `test_errors.py` | Exception hierarchy and `isinstance` chains |
| `test_config.py` | `RagConfig` defaults, validation, override |
| `test_chunker.py` | Section-boundary chunking, Hindi split, fallback to fixed-size, overlap correctness |
| `test_embedder.py` | `LocalEmbedderAdapter` returns correct shape; `RemoteEmbedderAdapter` mocks HTTP |
| `test_store.py` | FAISS upsert + search + delete; filter by jurisdiction; dimension mismatch raises `VectorStoreError` |
| `test_retriever.py` | RRF fusion output ordering; jurisdiction + date filters applied; `RetrievalError` on timeout |
| `test_reranker.py` | Score threshold filtering; top_k limit; stable ordering on ties |
| `test_citation.py` | VERIFIED / STALE / INAPPLICABLE / CONTRADICTED verdicts; effective-date edge cases |
| `test_corpus.py` | `CorpusVersion` checksum validation; `CorpusNotFoundError` on missing version |
| `test_ingestion.py` | Happy path end-to-end (mocked embedder + store); quality-gate rejection; duplicate detection |
| `test_boundary.py` | AST scan: no imports from `packages/ai`, `packages/shieldai`, `packages/workflow` |

**Target: ≥ 55 tests**

---

## 12. Dependency Rules

```
packages/rag  →  packages/domain    ✅ allowed
packages/rag  →  packages/database  ✅ allowed (FTS + storage)
packages/rag  →  stdlib             ✅ allowed
packages/rag  →  sentence-transformers, faiss-cpu, psycopg2  ✅ allowed
packages/rag  →  packages/ai        ❌ FORBIDDEN
packages/rag  →  packages/shieldai  ❌ FORBIDDEN
packages/rag  →  packages/workflow  ❌ FORBIDDEN
```

---

## 13. Allowed Third-Party Libraries

| Library | Purpose |
|---------|---------|
| `sentence-transformers` | Local embedding |
| `faiss-cpu` | Local vector index |
| `psycopg2-binary` | pgvector access |
| `pdfminer.six` or `pymupdf` | PDF parsing |
| `tiktoken` | Token counting approximation |
| `langdetect` | Language detection for chunker |
