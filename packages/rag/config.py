"""RAG configuration — all tuneable parameters in one place."""

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class RagConfig:
    chunk_size_tokens: int = 512
    chunk_overlap_tokens: int = 64
    min_chunk_tokens: int = 32
    embedder_type: str = "local"
    local_model_path: str = "models/legal-embed-v1"
    embedding_dim: int = 768
    embedding_batch_size: int = 32
    store_type: str = "faiss"
    faiss_index_path: str = "data/rag/faiss.index"
    pgvector_dsn: Optional[str] = None
    top_k_lexical: int = 20
    top_k_semantic: int = 20
    top_k_graph: int = 10
    top_k_final: int = 5
    rerank_threshold: float = 0.3
    citation_effective_date_check: bool = True
    citation_jurisdiction_check: bool = True
    retrieval_timeout_ms: float = 3000.0
    citation_timeout_ms: float = 500.0
    allowed_authority_classes: List[str] = field(
        default_factory=lambda: ["statute", "judgment", "procedure", "secondary"]
    )
