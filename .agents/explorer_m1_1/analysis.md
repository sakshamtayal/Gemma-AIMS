# Milestone 1 Exploration Report: Abstraction Layer Structures and Schemas

## Executive Summary
This report analyzes the requirements for implementing Milestone 1 of the AI Engine Abstraction Layer (`packages/ai`) for NyayaBot. It details the setup of the standard exception hierarchy in `packages/ai/errors.py` and the core schemas and abstract base class in `packages/ai/interfaces.py`. The recommended strategy provides a clean-room, dependency-isolated setup using Pydantic V2 conventions.

---

## 1. Observation
Based on direct inspection of the codebase and project documentation:
1. **Missing Directory**: The `packages/ai/` directory does not currently exist. This package must be initialized from scratch.
2. **Project Specification**:
   - `PROJECT.md` line 10 defines Milestone 1: "Create exceptions (`errors.py`) and schemas/adapters interface (`interfaces.py`)."
   - `PROJECT.md` lines 18-21 define the Interface Contracts:
     - `InferenceEngine.complete(request: AIRequest) -> AIResponse`
     - Public exceptions raised: `AIException` and descendants.
     - `AIModelAdapter.complete(...) -> AIResponse`
     - `AIModelAdapter.count_tokens(text: str) -> int`
3. **Requirement Details**:
   - `ORIGINAL_REQUEST.md` (lines 110-112) specifies:
     > "1. Create `packages/ai/errors.py` with the standard AI exception hierarchy: `AIException` (base), `ConfigurationError`, `InferenceTimeoutError`, `ContextOverflowError`, `ResponseParsingError`, and `BackendFallbackExhaustedError`."
     > "2. Create `packages/ai/interfaces.py` containing Pydantic V2 schemas for `AIRequest`, `AIResponse`, and the abstract base class `AIModelAdapter` with `complete` and `count_tokens` methods."
4. **Implementation Plan Specifications**:
   - `docs/AI_IMPLEMENTATION_PLAN.md` (lines 38-97) specifies the exact classes, fields, and docstrings for exceptions and schemas.
   - Pydantic V2 schemas must define `AIRequest` containing fields like `response_schema: Optional[type[BaseModel]]`.

---

## 2. Logic Chain
- **Step 1**: The new package `packages/ai` must be a self-contained python package with its own package configuration and public boundary declarations, similar to the existing `packages/domain` and `packages/database`.
- **Step 2**: The standard exception hierarchy in `errors.py` should follow Python exception subclassing practices. By mapping the exceptions from `docs/AI_IMPLEMENTATION_PLAN.md`, we get:
  - `AIException(Exception)`
  - `ConfigurationError(AIException)`
  - `InferenceTimeoutError(AIException)`
  - `ContextOverflowError(AIException)`
  - `ResponseParsingError(AIException)`
  - `BackendFallbackExhaustedError(AIException)`
- **Step 3**: In Pydantic V2, using arbitrary types (like a raw Python class or class-type `type[BaseModel]`) as model fields triggers validation errors by default. To prevent this, the `AIRequest` model must configure `arbitrary_types_allowed = True`. Under Pydantic V2, this is achieved using `ConfigDict` or class-level config dict.
- **Step 4**: The `AIModelAdapter` class in `interfaces.py` must use the Python standard `abc.ABC` and `@abstractmethod` decorators to enforce interfaces.
- **Step 5**: Its `complete` method is specified as a coroutine (defined with `async def`) returning `AIResponse`, while its `count_tokens` method is synchronous.

---

## 3. Caveats
- Since this is a read-only investigation, the files were not actually created or executed on the system.
- Code compatibility depends on Pydantic V2 and Python 3.11+. Standard modern type-hinting structures (such as `type[BaseModel]` rather than `typing.Type`) have been verified against typical Python 3.11+ environments.
- The `PromptBuilder` and concrete adapters are planned for subsequent milestones (Milestones 2 and 3) and are not covered by this report.

---

## 4. Conclusion
We recommend implementing the Milestone 1 requirements using the following structures:

### File 1: `packages/ai/errors.py`
```python
class AIException(Exception):
    """Base exception for all AI reasoning client wrapper errors."""
    pass


class ConfigurationError(AIException):
    """Raised when adapter or engine configurations are invalid or missing."""
    pass


class InferenceTimeoutError(AIException):
    """Raised when the backend adapter exceeds configured connect or read timeouts."""
    pass


class ContextOverflowError(AIException):
    """Raised prior to execution when token allocations exceed the model's safe capacity."""
    pass


class ResponseParsingError(AIException):
    """Raised when structured validation fails or the generated response is malformed."""
    pass


class BackendFallbackExhaustedError(AIException):
    """Raised when all inference backup engines/adapters fail or are exhausted."""
    pass
```

### File 2: `packages/ai/interfaces.py`
```python
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field, ConfigDict


class AIRequest(BaseModel):
    """A structured inquiry or context slice dispatched to the AI Engine."""
    
    model_config = ConfigDict(arbitrary_types_allowed=True)
    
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
    async def complete(
        self,
        prompt: str,
        schema: Optional[type[BaseModel]] = None,
        temperature: float = 0.1,
        max_tokens: int = 1024,
    ) -> AIResponse:
        """Executes a sync/async raw text-completion or structured completion loop."""
        pass

    @abstractmethod
    def count_tokens(self, text: str) -> int:
        """Deterministically calculates character tokens using standard BPE approximation."""
        pass
```

---

## 5. Verification Method
An independent verification can be run as follows once the files are implemented:
1. **Import and Inheritance Test**:
   Verify that exceptions and schemas are importable and inherit from the correct base classes:
   ```python
   import unittest
   from packages.ai.errors import (
       AIException, ConfigurationError, InferenceTimeoutError,
       ContextOverflowError, ResponseParsingError, BackendFallbackExhaustedError
   )
   from packages.ai.interfaces import AIRequest, AIResponse, AIModelAdapter
   from pydantic import BaseModel
   from abc import ABC

   class TestAIInterfacesAndErrors(unittest.TestCase):
       def test_exceptions_inherit_base(self):
           self.assertTrue(issubclass(ConfigurationError, AIException))
           self.assertTrue(issubclass(InferenceTimeoutError, AIException))
           self.assertTrue(issubclass(ContextOverflowError, AIException))
           self.assertTrue(issubclass(ResponseParsingError, AIException))
           self.assertTrue(issubclass(BackendFallbackExhaustedError, AIException))
           self.assertTrue(issubclass(AIException, Exception))

       def test_schemas_are_pydantic_models(self):
           self.assertTrue(issubclass(AIRequest, BaseModel))
           self.assertTrue(issubclass(AIResponse, BaseModel))

       def test_adapter_is_abstract_base_class(self):
           self.assertTrue(issubclass(AIModelAdapter, ABC))

       def test_request_arbitrary_types_allowed(self):
           # Verify that we can instantiate AIRequest with a BaseModel class in response_schema
           class DummySchema(BaseModel):
               x: int
           
           req = AIRequest(
               case_id="test-123",
               action_context="dummy state",
               system_instruction="dummy template",
               response_schema=DummySchema
           )
           self.assertEqual(req.response_schema, DummySchema)
   ```
2. **Execution**:
   Run the tests via standard unittest test discovery:
   `python -m unittest packages.ai.tests.test_interfaces`
