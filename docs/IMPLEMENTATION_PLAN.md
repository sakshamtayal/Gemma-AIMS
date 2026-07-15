# IMPLEMENTATION_PLAN.md — NyayaBot

**Version:** 1.0.0
**Status:** Phase 1 — Ready for Implementation
**Owner:** NyayaBot Engineering Team
**Last Updated:** 14 July 2026

---

## Executive Summary

This document defines the complete implementation plan for NyayaBot Phase 1 (MVP). It breaks the system into 8 packages with strict dependency ordering, defines interfaces, milestones, and Definition of Done for each. The architecture is derived from the 13 design documents in `docs/`. No package contains SQL, model inference, UI code, or external services unless explicitly listed.

---

## Package Dependency Graph

```
                    ┌──────────┐
                    │    UI    │ (SvelteKit)
                    └────┬─────┘
                         │ depends on
                    ┌────▼─────┐
                    │   API    │ (FastAPI)
                    └────┬─────┘
                         │ depends on
                    ┌────▼─────┐
                    │ WORKFLOW │ (Agent Loop)
                    └────┬─────┘
                         │ depends on
              ┌──────────┼──────────┐
              │          │          │
         ┌────▼───┐ ┌───▼────┐ ┌──▼──────┐
         │   AI   │ │  RAG   │ │ SHIELDAI│
         └────┬───┘ └───┬────┘ └────┬────┘
              │         │           │
              └─────────┼───────────┘
                        │ all depend on
                   ┌────▼─────┐
                   │ DATABASE │ (SQLite/SQLCipher)
                   └────┬─────┘
                        │ depends on
                   ┌────▼─────┐
                   │  DOMAIN  │ (Pure data classes)
                   └──────────┘
```

**Invariant:** `packages/domain` has zero internal dependencies. Everything depends on domain. Domain depends on nothing.

---

## Package: `packages/domain`

### Purpose
Pure Python data classes representing the legal domain. No I/O, no database, no AI, no UI. These are the types every other package uses.

### Entities

| Entity | Fields | Validation |
|---|---|---|
| `Case` | id, user_problem, language, jurisdiction, status, created_at, updated_at | language in supported list, status in enum |
| `Fact` | id, case_id, category, statement, source, confirmed, timestamp | category in FactCategory enum |
| `Evidence` | id, case_id, evidence_type, description, file_hash, file_path, status, provided_at | evidence_type in enum, status in enum |
| `LegalIssue` | id, case_id, domain, description, identified_at | domain in LegalDomain enum |
| `ApplicableLaw` | id, legal_issue_id, statute_id, section_number, section_title, relevance, retrieved_at | statute_id format valid |
| `Citation` | id, source_id, citation_text, section_ref, status, verified_at | status in CitationStatus enum |
| `Strategy` | id, case_id, options, recommended_path, rationale, confidence, created_at | options non-empty list |
| `Draft` | id, case_id, draft_type, title, content, citations_used, trust_score, version, created_at | draft_type in DraftType enum |
| `Timeline` | id, case_id, steps, estimated_duration_days, status, created_at | steps non-empty list |
| `TrustReport` | id, source_id, overall_score, risk_level, components, citations, warnings, generated_at | score 0.0-1.0, risk_level in enum |

### Exports (Public Interface)

```python
# packages/domain/__init__.py
from .case import Case, CaseStatus
from .fact import Fact, FactCategory
from .evidence import Evidence, EvidenceStatus, EvidenceType
from .legal_issue import LegalIssue, LegalDomain
from .applicable_law import ApplicableLaw
from .citation import Citation, CitationStatus
from .strategy import Strategy, StrategyOption
from .draft import Draft, DraftType
from .timeline import Timeline, TimelineStep
from .trust_report import TrustReport, TrustComponent, RiskLevel
from .enums import CaseStatus, FactCategory, EvidenceStatus, EvidenceType, LegalDomain, CitationStatus, DraftType, RiskLevel
from .errors import DomainError, ValidationError, EntityNotFoundError
```

### Dependencies
**None.** Zero imports from other NyayaBot packages. Only Python stdlib (`dataclasses`, `datetime`, `enum`, `uuid`, `typing`).

### Definition of Done

- [ ] All 10 entity dataclasses implemented with type hints
- [ ] All enums defined
- [ ] `__init__.py` exports all public types
- [ ] `errors.py` defines `DomainError`, `ValidationError`, `EntityNotFoundError`
- [ ] Unit tests: 100% coverage on validation logic
- [ ] No imports from any other `packages/*` module
- [ ] No I/O (no file reads, no database, no HTTP)
- [ ] Package installs cleanly: `pip install -e packages/domain`
- [ ] `pyproject.toml` defined with zero external dependencies

### Milestone: DOMAIN-READY
Package is frozen. No further changes to entity schemas without architecture review.

---

## Package: `packages/database`

**Prerequisite:** [DATABASE_IMPLEMENTATION_PLAN.md](DATABASE_IMPLEMENTATION_PLAN.md) is Milestone 1A and is the binding implementation contract for this package. The earlier details in this section are superseded where they conflict with it.

### Purpose
SQLite/SQLCipher persistence layer. It persists the `Case` aggregate atomically, manages separate session/consent and read-only corpus stores, and coordinates encrypted evidence/artifact blob metadata. It exposes aggregate contracts, never public child repositories.

### Dependencies
- `packages/domain` — all entities

### Exports (Public Interface)

```python
# packages/database/__init__.py
from .connection import CaseDB, SessionDB, CorpusDB
from .repositories import (
    CaseRepository,
    SessionRepository,
    CorpusRepository,
)
from .artifact_store import ArtifactStore
from .migrations import migrate
from .errors import DatabaseError, ConnectionError, MigrationError
```

### Internal Structure

```
packages/database/
├── __init__.py
├── connection.py          # KnowledgeDB, SessionDB, UserDB — connection management
├── repositories/
│   ├── __init__.py
│   ├── case.py            # public CaseRepository aggregate boundary
│   ├── session.py         # public SessionRepository
│   └── corpus.py          # public read-only CorpusRepository
├── mappers/               # private Case child persistence helpers
├── artifact_store.py      # encrypted blob staging, integrity, recovery
├── migrations/
│   ├── __init__.py
│   └── v001_initial.py    # Initial schema
└── errors.py
```

### Definition of Done

- [ ] `CaseRepository` is the only public repository for Case children; `SessionRepository` and read-only `CorpusRepository` are separate
- [ ] Every Case commit uses one SQLCipher transaction with database CAS, idempotency, Case-event persistence, and redacted audit append
- [ ] Separate Case (SQLCipher), session (SQLCipher), and corpus (signed read-only) connections work
- [ ] Repositories return domain entities/resources, not dicts or ORM objects
- [ ] Migration framework with version tracking (`PRAGMA user_version`)
- [ ] Unit tests and integration tests cover concurrent CAS, rollback, idempotency, append-only audit, read-only corpus, and blob recovery
- [ ] Integration tests: SQLCipher encryption verified (cannot read without key)
- [ ] `packages/domain` is the ONLY NyayaBot dependency
- [ ] No AI, no RAG, no ShieldAI, no UI imports
- [ ] Migration v001_initial implements schema from docs/DATABASE.md

### Milestone: DATABASE-READY
All schemas frozen. Migrations tested. Repositories return domain entities.

---

## Package: `packages/ai`

### Purpose
Gemma model integration via llama.cpp. Handles model loading, prompt assembly, GBNF grammar enforcement, and model fallback chain.

### Dependencies
- `packages/domain` — error types only
- `packages/database` — NONE (AI doesn't directly access DB; receives context as strings)

### Exports (Public Interface)

```python
# packages/ai/__init__.py
from .engine import InferenceEngine
from .prompt import PromptBuilder
from .grammar import load_grammar, validate_output
from .model_selector import select_best_model, ModelInfo
from .errors import InferenceError, ModelLoadError, GrammarError
```

### Internal Structure

```
packages/ai/
├── __init__.py
├── engine.py              # InferenceEngine — wraps llama.cpp server
├── prompt.py              # PromptBuilder — assembles system + context + history
├── grammar.py             # GBNF grammar loading and validation
├── model_selector.py      # RAM detection, model selection, fallback chain
├── errors.py
└── tests/
    ├── test_prompt.py
    ├── test_grammar.py
    └── test_model_selector.py
```

### Key Interfaces

```python
class InferenceEngine:
    async def complete(self, prompt: str, grammar: str | None = None) -> dict:
        """Send prompt to llama.cpp, return parsed JSON response."""
        ...

class PromptBuilder:
    def build(self, system: str, context: str, history: str, query: str, model_size: str) -> str:
        """Assemble prompt with token budgets per model size."""
        ...

def select_best_model(available_ram_gb: int, model_dir: str) -> ModelInfo:
    """Select largest model that fits in available RAM."""
    ...
```

### Definition of Done

- [ ] `InferenceEngine` communicates with llama.cpp server on localhost:8080
- [ ] `PromptBuilder` implements token budgets from docs/AI_ARCHITECTURE.md (2B: 3800, 9B: 6300, 27B: 11000)
- [ ] GBNF grammar loads and validates against expected JSON schema
- [ ] `select_best_model` implements fallback chain: 27B → 9B → 2B
- [ ] Unit tests: prompt assembly, grammar validation, model selection
- [ ] Integration tests: actual inference against running llama.cpp (optional — can mock for CI)
- [ ] No database imports
- [ ] No RAG, ShieldAI, workflow, API, or UI imports

### Milestone: AI-READY
Prompt assembly and grammar enforcement working. Model fallback chain tested.

---

## Package: `packages/rag`

### Purpose
Retrieval-Augmented Generation pipeline. Hybrid search (FAISS + FTS5), query decomposition, reranking, hierarchical chunk assembly.

### Dependencies
- `packages/domain` — error types
- `packages/database` — CorpusRepository (read-only)

### Exports (Public Interface)

```python
# packages/rag/__init__.py
from .retriever import Retriever
from .query_decomposer import QueryDecomposer, QueryTarget
from .reranker import Reranker, ScoredChunk
from .chunk_assembler import ChunkAssembler, Chunk
from .errors import RetrievalError, IndexError, EmbeddingError
```

### Internal Structure

```
packages/rag/
├── __init__.py
├── retriever.py           # Retriever — orchestrates dense + sparse search
├── query_decomposer.py    # QueryDecomposer — splits into statute/judgment/procedure queries
├── reranker.py            # Reranker — RRF fusion + cross-encoder
├── chunk_assembler.py     # ChunkAssembler — hierarchical assembly
├── embeddings.py          # EmbeddingModel — wraps BGE-M3 through llama.cpp
├── errors.py
└── tests/
    ├── test_retriever.py
    ├── test_query_decomposer.py
    └── test_reranker.py
```

### Key Interfaces

```python
class Retriever:
    async def search(self, query: str, top_k: int = 5) -> list[Chunk]:
        """Execute hybrid search across statute + judgment + procedure indices."""
        ...

class QueryDecomposer:
    def decompose(self, query: str) -> list[QueryTarget]:
        """Split query into domain-specific sub-queries with index targets."""
        ...

class Reranker:
    def fuse_and_rerank(self, dense: list[ScoredChunk], sparse: list[ScoredChunk], top_k: int) -> list[Chunk]:
        """RRF fusion, optionally cross-encoder reranking."""
        ...

class ChunkAssembler:
    def assemble(self, chunks: list[Chunk]) -> list[Chunk]:
        """Add parent context and cross-references. Deduplicate."""
        ...
```

### Definition of Done

- [ ] `Retriever.search()` executes FAISS + FTS5 in parallel, fuses with RRF
- [ ] `QueryDecomposer` produces statute, judgment, and procedure queries
- [ ] `ChunkAssembler` adds parent chapter context and cross-referenced sections
- [ ] Embeddings generated via BGE-M3 through llama.cpp embedding endpoint
- [ ] Unit tests: query decomposition, RRF fusion, chunk assembly (mock FAISS)
- [ ] Integration tests: retrieval against actual knowledge DB with known queries
- [ ] Only depends on `packages/domain` and `packages/database`

### Milestone: RAG-READY
Hybrid search returns correctly assembled, deduplicated chunks with parent context.

---

## Package: `packages/shieldai`

### Purpose
Legal Trust Layer. Triple-checkpoint architecture: input guard, intermediate guard, output guard. PII detection, citation verification, grounding check, hallucination detection, trust scoring.

### Dependencies
- `packages/domain` — TrustReport, Citation, RiskLevel
- `packages/database` — CorpusRepository (for citation existence check)
- `packages/rag` — NONE (ShieldAI receives text, not RAG internals)

### Exports (Public Interface)

```python
# packages/shieldai/__init__.py
from .input_guard import InputGuard, InputVerdict
from .intermediate_guard import IntermediateGuard, IntermediateVerdict
from .output_guard import OutputGuard, OutputVerdict
from .pii_detector import PIIDetector, PIIDetection
from .citation_verifier import CitationVerifier, CitationResult
from .grounding_checker import GroundingChecker, GroundingResult
from .trust_scorer import TrustScorer, TrustScore
from .errors import ShieldError, InjectionDetectedError, PIIDetectedError
```

### Internal Structure

```
packages/shieldai/
├── __init__.py
├── input_guard.py         # Prompt injection, jailbreak, scope, emergency detection
├── intermediate_guard.py  # Citation existence + accuracy, grounding check
├── output_guard.py        # PII re-scan, disclaimer enforcement, final trust report
├── pii_detector.py        # Regex + NER PII detection and masking
├── citation_verifier.py   # Citation existence + semantic accuracy check
├── grounding_checker.py   # Claim-to-source embedding similarity check
├── trust_scorer.py        # Weighted scoring across all components
├── patterns.py            # Regex patterns (injection, PII, emergency keywords)
├── errors.py
└── tests/
    ├── test_input_guard.py
    ├── test_pii_detector.py
    ├── test_citation_verifier.py
    └── test_trust_scorer.py
```

### Key Interfaces

```python
class InputGuard:
    def verify(self, text: str) -> InputVerdict:
        """Check for injection, jailbreak, scope violation, emergency, PII."""
        ...

class IntermediateGuard:
    def verify(self, tool_output: dict, retrieved_sources: list[str]) -> IntermediateVerdict:
        """Check citations exist, claims are grounded in sources."""
        ...

class OutputGuard:
    def verify(self, final_response: str, verification_context: dict) -> OutputVerdict:
        """PII re-scan, disclaimer check, generate TrustReport."""
        ...

class PIIDetector:
    def detect(self, text: str) -> list[PIIDetection]: ...
    def mask(self, text: str, detections: list[PIIDetection]) -> str: ...

class TrustScorer:
    def calculate(self, components: dict) -> TrustScore:
        """Weighted average: citation 0.25, grounding 0.30, hallucination 0.20, PII 0.10, disclaimer 0.05, consistency 0.10."""
        ...
```

### Definition of Done

- [ ] Input guard detects all injection patterns from docs/SHIELDAI.md
- [ ] PII detector catches Aadhaar, PAN, mobile, email, Voter ID, passport, names
- [ ] Citation verifier checks existence (fast) and accuracy (semantic similarity)
- [ ] Grounding checker verifies claims against retrieved sources
- [ ] Trust scorer implements weighted formula from docs/SHIELDAI.md
- [ ] Output guard appends disclaimer if missing
- [ ] Unit tests: all guards tested with known-good and known-bad inputs
- [ ] Only depends on `packages/domain` and `packages/database`

### Milestone: SHIELDAI-READY
All three checkpoints pass tests. PII masking verified. Trust scores calibrated.

---

## Package: `packages/workflow`

### Purpose
Agent orchestrator. Implements the ReAct loop from docs/AI_ARCHITECTURE.md. Planner generates next action. Tool registry dispatches execution. State machine manages session lifecycle.

### Dependencies
- `packages/domain` — all entities
- `packages/database` — CaseRepository, SessionRepository
- `packages/ai` — InferenceEngine, PromptBuilder
- `packages/rag` — Retriever
- `packages/shieldai` — InputGuard, IntermediateGuard, OutputGuard

### Exports (Public Interface)

```python
# packages/workflow/__init__.py
from .orchestrator import Orchestrator
from .planner import Planner, AgentAction
from .tool_registry import ToolRegistry, Tool, ToolResult
from .state_machine import SessionState, AgentStatus
from .tools import SearchLawsTool, SearchJudgmentsTool, AskUserTool, DraftNoticeTool, DraftRTITool, DraftComplaintTool, VerifyCitationTool, TerminateTool
from .errors import WorkflowError, ToolExecutionError, MaxStepsExceededError
```

### Internal Structure

```
packages/workflow/
├── __init__.py
├── orchestrator.py        # Main ReAct loop
├── planner.py             # Planner — builds prompt, calls AI, parses action
├── tool_registry.py       # Tool discovery, validation, dispatch
├── state_machine.py       # SessionState, state transitions
├── tools/
│   ├── __init__.py
│   ├── search_laws.py
│   ├── search_judgments.py
│   ├── ask_user.py
│   ├── draft_notice.py
│   ├── draft_rti.py
│   ├── draft_complaint.py
│   ├── verify_citation.py
│   └── terminate.py
├── loop_detector.py       # Detect infinite loops
├── errors.py
└── tests/
    ├── test_orchestrator.py
    ├── test_planner.py
    ├── test_tool_registry.py
    └── test_loop_detector.py
```

### Key Interfaces

```python
class Orchestrator:
    async def process(self, session_state: SessionState) -> AgentResponse:
        """Run ReAct loop until termination or max steps."""
        ...

class Planner:
    async def plan(self, state: SessionState, shieldai_feedback: dict | None = None) -> AgentAction:
        """Generate next action using AI inference."""
        ...

class Tool(Protocol):
    name: str
    description: str
    parameters: dict
    requires_shieldai: bool
    is_readonly: bool
    timeout: int
    async def execute(self, params: dict, session: SessionState) -> ToolResult: ...
```

### Definition of Done

- [ ] `Orchestrator.process()` implements the full ReAct loop from docs/AI_ARCHITECTURE.md
- [ ] `Planner.plan()` assembles prompt with correct token budgets, parses GBNF-constrained JSON
- [ ] `ToolRegistry` discovers tools, validates params, dispatches execution
- [ ] All 8 tools implemented per docs/AI_ARCHITECTURE.md specifications
- [ ] Loop detection prevents >3 consecutive identical actions
- [ ] Max steps (15) enforced. Max replan (3) enforced.
- [ ] ShieldAI checkpoints called at correct boundaries (input before plan, intermediate after tool, output before delivery)
- [ ] Unit tests: planner output parsing, tool registry dispatch, loop detection
- [ ] Integration tests: full ReAct loop with mocked AI/RAG/ShieldAI

### Milestone: WORKFLOW-READY
Full agent loop functional. All tools dispatchable. ShieldAI checkpoints integrated.

---

## Package: `packages/api`

### Purpose
FastAPI server. REST endpoints + WebSocket for UI communication. Serves static UI files. All endpoints defined in docs/API.md.

### Dependencies
- `packages/domain` — all entities
- `packages/workflow` — Orchestrator
- `packages/database` — all repositories
- (No direct dependency on ai, rag, shieldai — workflow orchestrates those)

### Exports (Public Interface)

```python
# packages/api/__init__.py
from .app import create_app
from .routes import router
from .schemas import RequestSchemas, ResponseSchemas
from .websocket import WebSocketManager
```

### Internal Structure

```
packages/api/
├── __init__.py
├── app.py                 # FastAPI app factory
├── routes/
│   ├── __init__.py
│   ├── health.py
│   ├── sessions.py        # CRUD sessions
│   ├── query.py           # POST /query, WebSocket /ws
│   ├── drafts.py          # Draft listing, download, regenerate
│   ├── evidence.py        # Evidence upload, listing, delete
│   ├── trust.py           # Trust report retrieval
│   └── export.py          # Session export
├── websocket.py           # WebSocket manager
├── schemas.py             # Pydantic request/response models
├── middleware.py           # Error handling, logging
├── errors.py
└── tests/
    ├── test_health.py
    ├── test_sessions.py
    └── test_query.py
```

### Key Interfaces

```python
def create_app(orchestrator: Orchestrator, session_repo: SessionRepository, ...) -> FastAPI:
    """Factory function. All dependencies injected."""
    ...

# Endpoints (per docs/API.md)
GET    /api/v1/health
POST   /api/v1/sessions
GET    /api/v1/sessions
GET    /api/v1/sessions/{id}
DELETE /api/v1/sessions/{id}
POST   /api/v1/sessions/{id}/query
WS     /ws/sessions/{id}
GET    /api/v1/sessions/{id}/drafts
GET    /api/v1/sessions/{id}/drafts/{id}/download
POST   /api/v1/sessions/{id}/drafts/{id}/regenerate
GET    /api/v1/sessions/{id}/evidence
POST   /api/v1/sessions/{id}/evidence
DELETE /api/v1/sessions/{id}/evidence/{id}
GET    /api/v1/sessions/{id}/trust
POST   /api/v1/sessions/{id}/export
```

### Definition of Done

- [ ] All endpoints from docs/API.md implemented
- [ ] WebSocket endpoint streams status events per docs/API.md protocol
- [ ] Pydantic schemas validate all request/response bodies
- [ ] Error responses follow standard format from docs/API.md
- [ ] Static UI files served from `src/www/`
- [ ] Server binds to 127.0.0.1:8787 only
- [ ] Unit tests: all endpoints with mocked workflow
- [ ] Integration tests: end-to-end query flow

### Milestone: API-READY
All endpoints functional. WebSocket streaming working. Static UI served.

---

## Package: `packages/ui`

### Purpose
SvelteKit web UI. Single-page application with three-panel layout from docs/UI_ARCHITECTURE.md. Communicates with API via REST + WebSocket.

### Dependencies
- `packages/api` — (dev dependency only; communicates via HTTP/WS at runtime)
- No Python package dependency. UI is a separate SvelteKit project.

### Internal Structure

```
packages/ui/
├── package.json
├── svelte.config.js
├── vite.config.js
├── src/
│   ├── app.html
│   ├── app.css
│   ├── lib/
│   │   ├── stores.js          # Svelte stores (session, messages, trust, evidence, drafts)
│   │   ├── api.js             # REST + WebSocket client
│   │   └── components/
│   │       ├── Header.svelte
│   │       ├── ConversationPanel.svelte
│   │       ├── MessageList.svelte
│   │       ├── UserMessage.svelte
│   │       ├── AgentMessage.svelte
│   │       ├── TrustBadge.svelte
│   │       ├── InputBar.svelte
│   │       ├── ContextPanel.svelte
│   │       ├── TrustReport.svelte
│   │       ├── EvidencePanel.svelte
│   │       ├── DraftPanel.svelte
│   │       ├── LegalContext.svelte
│   │       ├── SessionList.svelte
│   │       └── Settings.svelte
│   └── routes/
│       ├── +layout.svelte
│       └── +page.svelte
├── static/
│   └── fonts/                 # Noto Sans family
└── tests/
    └── (Playwright e2e tests)
```

### Definition of Done

- [ ] Three-panel layout implemented per docs/UI_ARCHITECTURE.md
- [ ] WebSocket client handles all status events + message streaming
- [ ] Trust badge displayed on every agent message with color coding
- [ ] Evidence upload with file picker
- [ ] Draft download and print
- [ ] Settings panel with language, model, theme controls
- [ ] Fonts bundled (Noto Sans + Noto Sans Devanagari + Noto Sans Tamil + Noto Sans Bengali)
- [ ] Builds to static files (SvelteKit static adapter)
- [ ] CSS builds with Tailwind, treeshaken
- [ ] Accessibility: WCAG 2.1 AA (color contrast, keyboard nav, ARIA labels, focus indicators)
- [ ] Print styles for documents and trust reports
- [ ] Mobile-responsive layout (context panel collapses to tab bar)
- [ ] Offline indicator shows when backend unreachable

### Milestone: UI-READY
Full UI functional. All panels working. Accessibility verified. Builds to static.

---

## Implementation Order (Phase 1)

```
Week 1-2:  packages/domain        (pure data classes, zero deps)
Week 3:    Milestone 1A           (approve DATABASE_IMPLEMENTATION_PLAN.md)
Week 4-5:  packages/database      (aggregate repository and separate stores)
           ─────────────────────   FOUNDATION COMPLETE
Week 5-6:  packages/ai            (prompt assembly, grammar)
Week 5-6:  packages/rag           (retrieval pipeline — parallel with ai)
Week 7-8:  packages/shieldai      (trust layer — needs domain + database)
           ─────────────────────   ENGINE COMPLETE
Week 9-10: packages/workflow      (orchestrator — needs all engine packages)
Week 11-12: packages/api          (endpoints — needs workflow)
Week 11-12: packages/ui           (frontend — parallel with api)
           ─────────────────────   PHASE 1 COMPLETE
```

**Parallelism notes:**
- `packages/ai` and `packages/rag` can be built simultaneously (different engineers, no mutual dependency)
- `packages/api` and `packages/ui` can be built simultaneously (API provides mock responses, UI tests against mocks)
- `packages/shieldai` can start after `packages/database` (needs CorpusRepository for citation checks)

---

## Cross-Cutting Concerns

### `packages/shared` (Optional — extract if duplication emerges)

If 3+ packages need the same utility, extract to `packages/shared`:

```
packages/shared/
├── __init__.py
├── logging.py             # Structured logger with PII masking
├── config.py              # Configuration loader (nyayabot.yaml)
├── errors.py              # Base error classes
└── types.py               # Shared type aliases
```

**Decision:** Do NOT create `packages/shared` in Phase 1. Only extract when duplication is proven (at least 3 occurrences across packages). Premature shared packages create coupling.

### Testing Strategy

| Level | Framework | Coverage Target | Location |
|---|---|---|---|
| Unit | pytest | > 90% per package | `packages/*/tests/` |
| Integration | pytest-asyncio | Critical paths | `tests/integration/` |
| E2E (API) | httpx + pytest | All endpoints | `tests/e2e/` |
| E2E (UI) | Playwright | Core user journeys | `packages/ui/tests/` |

### Configuration

Single `nyayabot.yaml` at project root (per docs/DEPLOYMENT.md). Each package reads its own config section. No hardcoded paths or settings.

### Error Handling

Domain errors (defined in `packages/domain/errors.py`) are the canonical error types. Other packages wrap them or define package-specific errors that inherit from `DomainError`. API layer converts all errors to standard JSON error responses (per docs/API.md).

---

## Milestones Summary

| Milestone | Packages | Gate |
|---|---|---|
| DOMAIN-READY | domain | All entities + enums + errors. 100% test coverage. Zero deps. |
| DATABASE-READY | database | All repos returning domain entities. Encryption verified. Migrations working. |
| AI-READY | ai | Prompt assembly + grammar + model selection. |
| RAG-READY | rag | Hybrid search + chunk assembly + reranking. |
| SHIELDAI-READY | shieldai | All 3 guards tested. PII masking. Trust scoring. |
| WORKFLOW-READY | workflow | Full ReAct loop. All 8 tools. ShieldAI integration. |
| API-READY | api | All endpoints. WebSocket streaming. |
| UI-READY | ui | Full UI. Accessibility. Static build. |
| **PHASE-1-COMPLETE** | all | MVP functional: legal query → strategy → draft → trust report |

---

*For implementation code and detailed API contracts, see docs/ directory.*
*This document supersedes any prior implementation sketches.*
