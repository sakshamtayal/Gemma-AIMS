# AI Package Architecture & Implementation Plan (`packages/ai`)

> **For Hermes:** Use the subagent-driven-development skill to implement this plan task-by-task.

**Goal:** Build the complete AI Engine Abstraction Layer (`packages/ai`) for NyayaBot, establishing an offline-first, model-agnostic, grammar-enforced, and token-budgeted pipeline matching the design guidelines in `AI_ARCHITECTURE.md`, `IMPLEMENTATION_PLAN.md`, and `DOMAIN_MODEL.md`.

**Architecture:** Model-agnostic abstraction utilizing unified Adapters, deterministic GBNF grammar constraints, structured Pydantic models for typings, explicit prompt builders with strict token-budget limits, retry policies, and an error handling model. The package serves as the pure reasoning client wrapper—completely separated from databases, workflows, RAG engines, or ShieldAI checks.

**Tech Stack:** Python 3.11+, SRE-grade libraries (`pydantic` for structured request/response types and JSON schema compilation, `tenacity` for robust transient failure retries), and Python standard libraries (`requests`, `json`, `jinja2`).

---

## 1. Package Goals & Core Responsibilities

The `packages/ai` package is isolated solely as an **AI Abstraction and Contract Layer**. It strictly operates under these boundaries:

### What the AI Package Owns:
1.  **AI Request/Response Dataclasses:** Unified, structured schemas (via Pydantic V2) for querying the engine and representing structured proposals.
2.  **Model Adapter Abstraction:** Unified interface (`AIModelAdapter`) allowing replaceable backends (llama.cpp server local API, local Ollama endpoints, OpenAI-style endpoints) behind one runtime config.
3.  **Deterministic Grammar & Typings:** Dynamic Python typing conversion to JSON schemas or GBNF grammar rules.
4.  **Token Budget Discipline:** Strict window-sizing strategies based on RAM configurations, throwing deterministic exceptions before model invocation if context overflows.
5.  **Clean Room Prompts:** Jinja2 system prompt and persona templates isolated within templates folder.
6.  **Fail-safe Isolation:** Retry policies, socket timeouts, backend selector fallback mechanics, and AI-specific exception hierarchy.

### What the AI Package MUST NOT Own:
1.  **Workflow/State Transitions:** Managing Case state values or transitions (this resides in `packages/workflow`).
2.  **Database/I/O Mutations:** Writing cases, facts, evidence, or session tables to SQLite (this resides in `packages/database`).
3.  **Active RAG Retrieval:** Executing FAISS vector searches or FTS5 indices (this resides in `packages/rag`).
4.  **Active ShieldAI Checking:** Evaluating prompt injection, masking PII, or performing citation grounding checks (this resides in `packages/shieldai`).
5.  **REST APIs and Web Frameworks:** Exposing FastAPI HTTP routers or Svelte UI configurations.

---

## 2. Public Interfaces & Contract Designs

The package exposes clean, highly restricted interfaces via `packages/ai/__init__.py`. All internal mechanics (particular adapters, engine retry loops, tokenizer rules) are completely hidden.

### 2.1 Public Exception Hierarchy (`packages/ai/errors.py`)
```python
class AIException(Exception):
    """Base exception for all packages/ai errors."""

class ConfigurationError(AIException):
    """Raised on missing model endpoints, mismatched formats, or invalid templates."""

class InferenceTimeoutError(AIException):
    """Raised when the backend adapter exceeds configured connect or read timeouts."""

class ContextOverflowError(AIException):
    """Raised prior to execution when token allocations exceed the model's safe capacity."""

class ResponseParsingError(AIException):
    """Raised when output fails schema validation or grammar structures are broken."""

class BackendFallbackExhaustedError(AIException):
    """Raised when both prime and fallback adapters fail all connection retries."""
```

### 2.2 Public Interfaces and Entities (`packages/ai/interfaces.py`)
```python
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field

class AIRequest(BaseModel):
    """A structured inquiry or context slice dispatched to the AI Engine."""
    case_id: str
    action_context: str = Field(description="Normalized context projection of current Case state.")
    system_instruction: str = Field(description="The worker system instruction/persona template name.")
    user_query: Optional[str] = Field(None, description="Optional original narrative or user question.")
    response_schema: Optional[type[BaseModel]] = Field(None, description="Compiled schema class expected on output.")
    temperature: float = Field(default=0.1, ge=0.0, le=1.0)
    max_tokens: int = Field(default=1024, ge=1)

class AIResponse(BaseModel):
    """A completely normalized, schema-validated reasoning output and action payload."""
    raw_output: str
    parsed_proposal: Optional[Dict[str, Any]] = None
    input_tokens_used: int
    output_tokens_used: int
    matched_schema_name: Optional[str] = None
    latency_ms: float

class AIModelAdapter(ABC):
    """Abstract interface supporting interchangeable model backends."""
    
    @abstractmethod
    async def complete(self, prompt: str, schema: Optional[type[BaseModel]] = None,
                       temperature: float = 0.1, max_tokens: int = 1024) -> AIResponse:
        """Executes a sync/async raw text-completion or structured completion loop."""
        pass

    @abstractmethod
    def count_tokens(self, text: str) -> int:
        """Deterministically calculates character tokens using standard BPE approximation."""
        pass
```

---

## 3. High-Level Internal Modules

### `packages/ai/serializers.py`
Shared translation logic between complex types. Specifically handles recursive converter helpers to serialize complex structures without calling plain outer dict casting (ensuring no `MappingProxyType` nested issues).

### `packages/ai/prompt.py` (`PromptBuilder`)
Responsible for strict budgeting. Since it's offline-first, token counts are constrained by physical hardware limitations (e.g. 4GB RAM 1B model, 16GB RAM 8B model). 
```
======================================================
[System Instruction / Persona template] (~500 tokens)
------------------------------------------------------
[Case state, Goals, Confirmed Facts context] (Targeted)
------------------------------------------------------
[Truncated History of interactions] (Budgeted sliding window)
------------------------------------------------------
[User Query / New input]
======================================================
```
- Implements strict budgeting check: throws `ContextOverflowError` if input token count exceeds maximum limit before hitting adapter.

### `packages/ai/adapters/`
Concrete implementations of the adapter abstraction:
-   `LlamaCppAdapter`: Communicates directly via llama.cpp `/completion` web port. Feeds standard GBNF grammars generated recursively from Pydantic schemas.
-   `OpenAIStyleAdapter`: Formats and communicates with standard OpenAI compatible local API ports (like Ollama `v1/chat/completions` or vLLM).

---

## 4. Atomic Implementation Checklist

*   **Task 6.1: Unified Exceptions & Base Schemas**
    *   Create `packages/ai/errors.py` with standard AI exceptions.
    *   Create `packages/ai/interfaces.py` containing Pydantic-based `AIRequest`, `AIResponse`, and abstract `AIModelAdapter`.
*   **Task 6.2: Serializer Layer & Structured Mapping Proxy**
    *   Create `packages/ai/serializers.py` containing recursive dict-freezer mapping proxy encoders/decoders to prevent Nested Dict crashes.
*   **Task 6.3: Token Estimator & Prompt Builder**
    *   Create `packages/ai/prompt.py` providing `PromptBuilder` with token calculation approximations (1 token ≈ 4 characters rule) and explicit budget limits based on model configurations (e.g. 2048-token context ceilings on ultra-compact models, throwing `ContextOverflowError` when limits are breached).
*   **Task 6.4: Compile Templates & Schemas**
    *   Create `packages/ai/templates/` directory containing Jinja2 template definitions for the AI workers: `intake.j2`, `planner.j2`, `synthesizer.j2`, `drafter.j2`. Ensure no business logic leaks into them.
*   **Task 6.5: Interoperable Adapters Layer**
    *   Create `packages/ai/adapters/` submodule marker and base connection setup.
    *   Implement `packages/ai/adapters/llama_cpp.py` incorporating raw socket timeouts, GBNF schema generation, and tenacity retry strategies.
    *   Implement `packages/ai/adapters/openai_style.py` representing OpenAI compatibility mapping for Ollama/vLLM.
*   **Task 6.6: Engine Fallback Handler**
    *   Implement `InferenceEngine` inside `packages/ai/engine.py` coordinating prime and backup selector adaptors. If Prime (llama_cpp) times out, swap instantly to Fallback (Ollama/vLLM) and log the event.
*   **Task 6.7: Wire initialization exports and packaging setup**
    *   Modify `packages/ai/__init__.py` to export only the 5 public protocols/abstract schemas, exceptions, and `InferenceEngine`. Hide all private modules and specific adapters.
    *   Create `packages/ai/pyproject.toml` with clean dependency tracking (zero dependencies outside domain).

---

## 5. Tests Required

*   `test_recursive_mapping_proxy_serialization`: Asserts that complex, deeply nested dictionary shapes convert to validated Pydantic models.
*   `test_prompt_builder_budget_enforcement`: Asserts that when a Case context exceeds the budgeted sliding ceiling bounds, `PromptBuilder` throws `ContextOverflowError` before executing completion.
*   `test_inference_engine_transparent_fallback`: Sets up a Mock Connection; simulates raw TCP timeout on Client prime adapter then asserts the engine automatically falls over to standard Ollama adapter and returns successful payload.
*   `test_grammar_enforced_parsing_safety`: Inserts broken JSON output from adapter (e.g. malformed JSON returned due to model issue), and asserts standard parsing logic intercepts it as a clean local `ResponseParsingError` without crashing.

---

## 6. Completion Criteria

*   Every public method and typing definition runs clean without any SQL imports, standard database writes, vector retrieves, or API controller decorators.
*   All token budgets prevent Out-Of-Memory hazards under constrained RAM allocations.
*   The entire test suite under `packages/ai/tests/` executes with 100% success inside local environment `uv run python -m unittest`.
