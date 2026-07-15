# RAG Package Implementation Plan (`packages/rag`)

> **For Hermes:** Use the subagent-driven-development skill to implement this plan task-by-task.

**Goal:** Build the complete Retrieval-Augmented Generation Layer (`packages/rag`) for NyayaBot, establishing an offline-first, deterministic, metadata-rich, and signed legal corpus retrieval engine. The package strictly provides exact citation lookup, hybrid semantic/keyword search, and legal authority chunk assembly matching standard architectures.

**Architecture:** A clear boundary built entirely around standard database-driven retrieval. The pipeline relies strictly on the read-only `CorpusRepository` connection to perform fast, local, deterministic search (FTS5 + exact metadata lookup), with a clean structure designed to accept dense embedding adapters if plugged in by downstream layers.

**Tech Stack:** Python 3.11+, standard libraries (`sqlite3`, `json`, `math`, `re`), and the frozen `packages/domain` and `packages/database` layers.

---

## 1. Package Vision & Architectural Responsibilities

The `packages/rag` package is the **Search, Retrieval, and Corpus Handling Layer** for NyayaBot. It sits beneath the workflow layer and directly utilizes the database layer to supply highly grounded legal resources (Statutes, Judgments, and RTI Procedures) to the reasoning models.

### Core Architectural Invariants:
1.  **Strict Offline-First Operation:** Zero external network calls. All retrieval runs locally against the signed SQLite corpus on the mobile device or private workspace.
2.  **Deterministic-First Pipeline:** Before running fuzzy semantic search, the engine executes exact structural lookup. If a user states a target citation (e.g., *Section 302 of the BNS*), the engine must perform a deterministic key lookup, bypassing probabilistic search entirely.
3.  **Strict Dependency Isolation:** `packages/rag` depends exclusively on `packages/domain` and `packages/database`. It is completely blind to `packages/ai` (it does not compile prompts or execute inference) and `packages/workflow` (it defines no case state changes).
4.  **No Hallucination Handling:** The RAG layer simply returns registered chunks, parent context strings, and metadata matches with perfect fidelity. It never performs safety checks, hallucination scores, or PII masking (these reside inside `packages/shieldai`).

---

## 2. Package Boundaries & Dependency Rules

```
                      ┌───────────────────────┐
                      │   packages/workflow   │
                      └──────────┬────────────┘
                                 │ uses
                      ┌──────────▼────────────┐
                      │     packages/rag      │
                      └────┬─────────────┬────┘
                           │             │
              depends on   │             │ depends on
              ┌────────────┘             └────────────┐
       ┌──────▼──────────┐                     ┌──────▼──────────┐
       │ packages/domain │                     │packages/database│
       └─────────────────┘                     └─────────────────┘
```

### Allowable Imports:
-   `from packages.domain import Case, Fact, ApplicableLaw, Citation` (and supporting types/enums).
-   `from packages.database import CorpusRepository, UnitOfWork, DatabaseException`.
-   Python standard library modules exclusively.

### Forbidden Imports (Strictly Enforced via AST boundaries):
-   No imports from `packages/ai`, `packages/shieldai`, `packages/workflow`, `packages/api`, or `packages/ui`.
-   No direct standard SQL execution against the primary Case database (all writes/updates of database states are strictly blocked here).

---

## 3. Public Interfaces (`packages/rag/interfaces.py`)

The package exposes clean, highly restricted public protocols. Implementations are kept private to protect internal database schemas and corpus files from leaking into upper layers.

### 3.1 Public Exception Class Hierarchy (`packages/rag/errors.py`)
```python
class RAGException(Exception):
    """Base exception class for all packages/rag failures."""

class CorpusActivationError(RAGException):
    """Raised when a corpus file is corrupted, untrusted, or has mismatched signatures."""

class CitationResolutionError(RAGException):
    """Raised when an exact structural reference lookup fails to resolve."""

class QueryDecompositionError(RAGException):
    """Raised when parsing or splitting complex queries into structural targets fails."""
```

### 3.2 Public Protocols & Entities (`packages/rag/interfaces.py`)
```python
from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from packages.domain.value_objects import Jurisdiction

class RetrievalChunk(BaseModel):
    """Structured segment of a legal source annotated with rich context metadata."""
    chunk_id: str
    source_collection: str = Field(description="Statute name, Landmark Judgments, or Procedural Guidelines.")
    parent_section_id: str = Field(description="Parent section identification for structural cross-referencing.")
    title: str = Field(description="Section heading index.")
    content: str = Field(description="Raw text segment of the statute, judgment holding, or procedure step.")
    cross_references: List[str] = Field(default_factory=list, description="Explicit section cross-references linked in section.")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Custom metadata tags (e.g. effective_date, volume).")

class RAGQuery(BaseModel):
    """Encapsulates a legal inquiry, restricting performance to particular scopes."""
    text: str
    jurisdiction: Jurisdiction
    limit: int = 5
    min_confidence: float = 0.0

class RetrievalEngine(ABC):
    """Abstract interface exposing atomic search and resolution pipelines."""

    @abstractmethod
    async def match_exact_citation(self, citation_string: str) -> Optional[RetrievalChunk]:
        """Resolves structural legal citations (e.g. 'BNS Section 302') directly inside the corpus db."""
        pass

    @abstractmethod
    async def retrieve_relevant_contexts(self, query: RAGQuery) -> List[RetrievalChunk]:
        """Performs optimized keyword + metadata hybrid matching across active legal indices."""
        pass
```

---

## 4. Internal Module Architecture

```
packages/rag/
├── __init__.py            # Clean exports: RetrievalEngine, RetrievalChunk, and exceptions
├── errors.py              # Normalized RAG Exception tree
├── interfaces.py          # Unified data contracts and ABC templates
├── parser/
│   ├── __init__.py
│   └── citation_regex.py  # Regex parsing, converting 'Sec 302 BNS' → StatuteID + SectionID
├── engine/
│   ├── __init__.py
│   ├── exact_lookup.py    # Maps exact parsed tokens directly to corpus statutes
│   └── hybrid_search.py   # Combines FTS5 keyword scoring with structural index weights
└── corpus/
    ├── __init__.py
    └── validator.py       # Checksum validation, manifest matching for certified packages
```

### 4.1 Citation Regex Resolver (`packages/rag/parser/citation_regex.py`)
Encapsulates string matching. Uses strict standard patterns to extract known legal abbreviations:
-   `BNS`, `BNSS`, `BSA`, `IPC`, `CrPC`, `IEA`, `RTI`
-   Captures exact digits and sub-clauses: e.g., `"Section 300(c)"` -> `{"section": "300", "subclause": "c"}`.
-   Yields typed citation query segments representing structural tokens.

### 4.2 Metadata & Hierarchy Assembler (`packages/rag/engine/hybrid_search.py`)
Responsible for **Hierarchical Context Reassembly**. 
When a chunk matches, it must not return floating, disconnected sentences.
-   **Anscestor Threading:** Retrieves the parent Chapter heading, Subchapter heading, and surrounding section titles to compile a deterministic context string for the AI adapter.
-   **Dependency Linking:** If a retrieved section references another Section within the corpus, the engine eagerly attempts to load the summary metadata for that cross-referenced target, preventing fragmented reasoning failures.

---

## 5. Detailed Implementation Checklist

*   **Task 6.1: Core Interfaces & Pydantic Retrieval Contracts**
    *   Create: `packages/rag/errors.py` (Exceptions tree).
    *   Create: `packages/rag/interfaces.py` defining `RetrievalChunk`, `RAGQuery`, and abstract `RetrievalEngine`.
*   **Task 6.2: Structural Citation Regex Parser**
    *   Create: `packages/rag/parser/citation_regex.py` compiling robust regex dictionaries for standard Indian statutes (BNS, BNSS, BSA, RTI Act).
*   **Task 6.3: Deterministic Metadata Lookup Engine (Task 6.3)**
    *   Create: `packages/rag/engine/exact_lookup.py` using a read-only SQLite `CorpusRepository` connection to execute direct matching. If regex yields matching tokens, retrieve the target chunk immediately with Ancestor Headings.
*   **Task 6.4: Local Keyword Hybrid Search Implementation**
    *   Create: `packages/rag/engine/hybrid_search.py` implementing FTS5-driven index matches across statutes and judgments. Uses mathematical weighting (Okapi BM25 scoring) to blend structured corpus indices with ranking thresholds.
*   **Task 6.5: Context Assembler & Cross-Reference Linker**
    *   Implement high-fidelity text reassembly inside `hybrid_search.py`, merging matched parent metadata, surrounding context bounds, and appending active cross-referenced section metadata summaries natively within the `RetrievalChunk` object.
*   **Task 6.6: Corpus Bundle Integrity Validator**
    *   Create: `packages/rag/corpus/validator.py` verifying checksum manifests and database indices for registered packs. Blocks load sequences immediately with `CorpusActivationError` if bundles are tampered or unsigned.
*   **Task 6.7: Public Exports Wire & Standalone Installation Setup**
    *   Modify: `packages/rag/__init__.py` exporting only the public API layer (protocols, contract types, exceptions, and the concrete `SQLiteRetrievalEngine` entry-point).
    *   Create: `packages/rag/pyproject.toml` establishing strict packaging specs (zero deps outside domain & database).

---

## 6. Required Test Specification Suite

*   `test_citation_parser_extracts_nested_subclauses`:
    *   Feeds strings `"BNS Section 300(4)(b)"`, `"Sec. 21 of RTI Act"`, `"302 IPC"` to `CitationParser` and asserts correct extraction of statute abbreviation, target section numbers, and nested subsection structures.
*   `test_exact_lookup_bypasses_semantic_search`:
    *   Configures a mock corpus; issues query with exact matching terms; asserts lookup completes instantly inside a single indexed metadata step, bypassing fuzzy FTS matching entirely.
*   `test_corpus_signature_verification_failure`:
    *   Feeds a modified/unsigned SQLite corpus dummy database path to the validator and asserts it raises `CorpusActivationError` immediately at load time.
*   `test_ancestor_hierarchy_context_reassembly`:
    *   Retrieves `"Section 302"` and asserts the assembled text contains `"Chapter XVI: Of Offences Affecting the Human Body -> Section 302: Punishment for Murder -> [Content]"` to prove full context grounding is preserved.

---

## 7. Package Completion Criteria

*   Every test in `packages/rag/tests/` passes cleanly within `< 0.5s` local processing boundaries.
*   Import boundaries are strictly enforced: no references to workflows, model inference hooks, or API gateway endpoints.
*   Zero SQL mutations are ever issued from this package. Every db interaction defaults to a `READONLY` connection.
