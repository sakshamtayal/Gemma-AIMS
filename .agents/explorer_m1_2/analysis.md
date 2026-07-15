# AI Engine Abstraction Layer: Milestone 1 Report

## Executive Summary
This report analyzes the requirements for building the abstraction layer and schemas for the **AI Engine Abstraction Layer** (`packages/ai`). Specifically, we examine:
1. **Exception Hierarchy (`packages/ai/errors.py`)**: A standard, model-agnostic, offline-first exception structure to safely capture engine, timeout, parser, context, and retry failures.
2. **Core Interface Schemas (`packages/ai/interfaces.py`)**: Pydantic V2 models for `AIRequest` and `AIResponse`, alongside the `AIModelAdapter` abstract base class.

Our investigation highlights two crucial design concerns:
* **Pydantic V2 Serialization Mismatch**: The inclusion of `type[BaseModel]` in `AIRequest.response_schema` raises a serialization crash under `model_dump_json()`. We propose a clear strategy (custom field serialization or serialization processing in `serializers.py`) to bypass this constraint.
* **Sync vs. Async Call Execution**: The implementation documents suggest an `async def complete` signature; however, the rest of the repository has exactly zero `async/await` usages. To prevent execution loop complexity, we recommend a synchronous `def complete` signature while supplying an asynchronous option.

---

## 1. Exception Hierarchy (`packages/ai/errors.py`)

To ensure clean error boundaries, the AI package needs an isolated hierarchy of exception classes. This keeps AI engine failures decoupled from domain exceptions and database exceptions, allowing callers to handle them specifically.

### 1.1 Exception Inheritance Tree
```
Exception (builtin)
 └── AIException (Base exception for the AI package)
      ├── ConfigurationError (Missing endpoints, keys, formats, or templates)
      ├── InferenceTimeoutError (Connection/read timeout on adapters)
      ├── ContextOverflowError (Input token budget exceeded context ceiling)
      ├── ResponseParsingError (Malformed JSON or schema validation failures)
      └── BackendFallbackExhaustedError (All primary/backup adapters failed)
```

### 1.2 Exception Specifications
* **`AIException`**: Base class. Inheriting from Python's standard `Exception`.
* **`ConfigurationError`**: Raised when model endpoints or required options are missing or mismatched, or templates fail to compile/load.
* **`InferenceTimeoutError`**: Raised when a raw socket connect or read timeout triggers during LLM completion.
* **`ContextOverflowError`**: Raised *before* dispatching requests if the prompt length exceeds the budgeted sliding context ceiling.
* **`ResponseParsingError`**: Raised when the response cannot be matched to the GBNF grammar or standard Pydantic schema validation fails.
* **`BackendFallbackExhaustedError`**: Raised when both the primary adapter (e.g. `LlamaCppAdapter`) and backup adapter (e.g. `OpenAIStyleAdapter`) fail or exhaust their retries.

---

## 2. Core Interface Schemas (`packages/ai/interfaces.py`)

The interface schemas enforce structured, model-agnostic input and output formats using Pydantic V2.

### 2.1 Schema Fields & Constraints

#### `AIRequest`
* **`case_id: str`**: Unique identifier for the Case.
* **`action_context: str`**: Normalized text projection representing the current Case state.
* **`system_instruction: str`**: Name of the target worker template (e.g., `'intake'`, `'planner'`).
* **`user_query: Optional[str] = None`**: Optional original raw user narrative.
* **`response_schema: Optional[type[BaseModel]] = None`**: Optional target Pydantic schema expected on output.
* **`temperature: float = 0.1`**: Temperature constraint, with boundaries `[0.0, 1.0]`.
* **`max_tokens: int = 1024`**: Max tokens constraint, with boundary `>= 1`.

#### `AIResponse`
* **`raw_output: str`**: Raw string text completed by the model.
* **`parsed_proposal: Optional[dict[str, Any]] = None`**: Fully parsed and schema-validated proposal payload.
* **`input_tokens_used: int`**: Evaluated input token count.
* **`output_tokens_used: int`**: Evaluated output token count.
* **`matched_schema_name: Optional[str] = None`**: Name of the matched schema class (if parsing succeeded).
* **`latency_ms: float`**: Client-side execution time in milliseconds.

---

## 3. Critical Design Decisions

### 3.1 Pydantic V2 Serialization Caveat (The `response_schema` field)
In Pydantic V2, placing a class reference such as `type[BaseModel]` inside a field validates correctly at runtime:
```python
request = AIRequest(case_id="1", action_context="ctx", system_instruction="intake", response_schema=MyModel)
```
However, attempting to serialize the request object directly using Pydantic's JSON serializations (`request.model_dump_json()`) or standard `json.dumps(request.model_dump())` causes a runtime serialization failure:
`Unable to serialize unknown type: <class 'pydantic._internal._model_construction.ModelMetaclass'>`

#### Recommended Fix Strategy:
1. **Custom Pydantic Serialization**: Configure a field-serializer directly within the `AIRequest` schema to convert class references to strings (or their names) for output, allowing safe JSON dump.
   ```python
   from pydantic import field_serializer

   @field_serializer('response_schema')
   def serialize_schema(self, schema: Optional[type[BaseModel]]) -> Optional[str]:
       return schema.__name__ if schema else None
   ```
2. **Mapping Proxy Serde Layer**: Address this in the upcoming `packages/ai/serializers.py` translation layer (Task 6.2). The dictionary-freezer must inspect and convert class references recursively before invoking any serializer dump.

### 3.2 Sync vs. Async Adapter Interface (`AIModelAdapter.complete`)
The default abstract contract suggested in the plan is asynchronous:
```python
async def complete(self, prompt: str, schema: Optional[type[BaseModel]] = None, ...) -> AIResponse
```
However:
* There are **zero asynchronous functions** (`async def`) defined in the database package (`packages/database`) or domain package (`packages/domain`). The entire system is built synchronously.
* Running asynchronous calls in an otherwise synchronous system forces callers to run event loops (`asyncio.run()`), which introduces performance and state tracking complexity.

#### Recommendation:
We recommend defining a **synchronous** `complete` method in the interface to align naturally with the rest of the codebase. Below, we provide both implementation strategies:

---

## 4. Proposed Implementation Code

### 4.1 Proposed `packages/ai/errors.py`
```python
"""Exception hierarchy for the NyayaBot AI Engine Abstraction Layer.

Represents exceptions raised during prompt compilation, LLM execution,
adapter completion, and response validation.
"""


class AIException(Exception):
    """Base exception for all packages/ai errors."""
    pass


class ConfigurationError(AIException):
    """Raised on missing model endpoints, mismatched formats, or invalid templates."""
    pass


class InferenceTimeoutError(AIException):
    """Raised when the backend adapter exceeds configured connect or read timeouts."""
    pass


class ContextOverflowError(AIException):
    """Raised prior to execution when token allocations exceed the model's safe capacity."""
    pass


class ResponseParsingError(AIException):
    """Raised when output fails schema validation or grammar structures are broken."""
    pass


class BackendFallbackExhaustedError(AIException):
    """Raised when both prime and fallback adapters fail all connection retries."""
    pass
```

### 4.2 Proposed `packages/ai/interfaces.py`
```python
"""Public interfaces and schema dataclasses for the AI Engine Abstraction Layer.

Defines Pydantic V2 models for requests/responses and the abstract base class
for backend model adapters.
"""

from abc import ABC, abstractmethod
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field, ConfigDict, field_serializer


class AIRequest(BaseModel):
    """A structured inquiry or context slice dispatched to the AI Engine."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    case_id: str
    action_context: str = Field(
        description="Normalized context projection of current Case state."
    )
    system_instruction: str = Field(
        description="The worker system instruction/persona template name."
    )
    user_query: Optional[str] = Field(
        None, description="Optional original narrative or user question."
    )
    response_schema: Optional[type[BaseModel]] = Field(
        None, description="Compiled schema class expected on output."
    )
    temperature: float = Field(
        default=0.1, ge=0.0, le=1.0, description="Inference sampling temperature."
    )
    max_tokens: int = Field(
        default=1024, ge=1, description="Max generated tokens limit."
    )

    @field_serializer('response_schema')
    def serialize_schema(self, schema: Optional[type[BaseModel]]) -> Optional[str]:
        """Convert response schema class reference to string name to allow safe JSON dump."""
        return schema.__name__ if schema else None


class AIResponse(BaseModel):
    """A completely normalized, schema-validated reasoning output and action payload."""

    raw_output: str
    parsed_proposal: Optional[Dict[str, Any]] = None
    input_tokens_used: int
    output_tokens_used: int
    matched_schema_name: Optional[str] = None
    latency_ms: float


class AIModelAdapter(ABC):
    """Abstract interface supporting interchangeable model backends (llama.cpp, Ollama, OpenAI)."""

    @abstractmethod
    def complete(
        self,
        prompt: str,
        schema: Optional[type[BaseModel]] = None,
        temperature: float = 0.1,
        max_tokens: int = 1024,
    ) -> AIResponse:
        """Executes a synchronous raw text-completion or structured completion loop."""
        pass

    @abstractmethod
    def count_tokens(self, text: str) -> int:
        """Deterministically calculates character tokens using standard BPE approximation."""
        pass
```

*Note: If an async implementation is absolutely required by subsequent tasks, modify the abstract method signature to `async def complete(...)` and use `asyncio` inside concrete adapters.*

---

## 5. Package Verification Strategy

### 5.1 Import Boundary Validation
To maintain clean packaging boundaries (preventing AI from importing database repositories or workflows directly), a dependency validator must be added as `packages/ai/tests/test_dependencies.py`.
It must verify:
* Permitted imports: Only standard library modules, `packages.domain`, and `pydantic`/`tenacity`/`jinja2`/`requests`.
* Prohibited imports: Must not import `packages.database` or `packages.workflow`.

### 5.2 Unit Verification Test
Create `packages/ai/tests/test_interfaces.py` to assert:
* `AIRequest` accepts valid params and successfully handles default fields.
* `AIRequest` rejects out-of-bounds `temperature` (e.g. `1.5` or `-0.1`) and `max_tokens` (e.g. `0` or `-10`).
* `AIRequest` serializes cleanly to JSON using `.model_dump_json()` despite the presence of `response_schema`.
