# Exploration Report: Milestone 1 - Abstraction Layer Structures and Schemas

This report provides a detailed analysis of the requirements and a recommended implementation strategy for Milestone 1 of the NyayaBot AI Engine Abstraction Layer.

---

## 1. Observation

During the read-only investigation, the following files and command outputs were examined:

1. **PROJECT.md** (Lines 10, 16-21, 23-32)
   ```markdown
   | 1 | Abstraction layer structures and schemas | Create exceptions (`errors.py`) and schemas/adapters interface (`interfaces.py`). | None | IN_PROGRESS |
   ...
   ## Interface Contracts
   ### packages/ai ↔ Caller (NyayaBot components)
   - `InferenceEngine.complete(request: AIRequest) -> AIResponse`
   - Public exceptions raised: `AIException` and descendants.
   - `AIModelAdapter.complete(...) -> AIResponse`
   - `AIModelAdapter.count_tokens(text: str) -> int`

   ## Code Layout
   - `packages/ai/errors.py`: Exception classes.
   - `packages/ai/interfaces.py`: AIRequest, AIResponse, and AIModelAdapter.
   ```

2. **docs/AI_IMPLEMENTATION_PLAN.md** (Lines 48-97, 130-132)
   ```python
   ### 2.2 Public Interfaces and Entities (`packages/ai/interfaces.py`)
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
   And Task 6.1 Requirements:
   ```markdown
   *   **Task 6.1: Unified Exceptions & Base Schemas**
       *   Create `packages/ai/errors.py` with standard AI exceptions.
       *   Create `packages/ai/interfaces.py` containing Pydantic-based `AIRequest`, `AIResponse`, and abstract `AIModelAdapter`.
   ```

3. **Pydantic V2 Command Execution**
   Running `python -c "import pydantic; print(pydantic.__version__)"` returned:
   ```
   2.13.4
   ```
   Testing Pydantic's support for `type[BaseModel]` via `python -c ...` verified that `type[BaseModel]` works natively for validation and dictionary dumping:
   ```
   schema_cls=<class '__main__.Dummy'>
   {'schema_cls': <class '__main__.Dummy'>}
   ```

---

## 2. Logic Chain

1. **Alignment with Architecture**: As outlined in `PROJECT.md`, the abstraction layer acts as a model-agnostic client wrapper. It must encapsulate all domain exceptions in `packages/ai/errors.py` and structural interfaces in `packages/ai/interfaces.py`.
2. **Pydantic V2 Support**: Since Pydantic V2 (`2.13.4`) is installed, the schemas `AIRequest` and `AIResponse` can use native Pydantic V2 typing, including the `type[BaseModel]` annotation for dynamically passing schema classes to adapters.
3. **Hierarchy of Exceptions**: To support robust error handling and adapter fallback logic (Milestone 4), the exception hierarchy must have `AIException` as its base. Specific exceptions (`ConfigurationError`, `InferenceTimeoutError`, `ContextOverflowError`, `ResponseParsingError`, `BackendFallbackExhaustedError`) must inherit from it to allow unified catching (`except AIException:`).
4. **Abstract Base Adapter**: `AIModelAdapter` must inherit from `abc.ABC` and enforce the signatures of `complete()` (asynchronous text/structured completion loop) and `count_tokens()` (synchronous BPE character-based approximation, which will be implemented as `1 token ≈ 4 characters` in Milestone 2).

---

## 3. Caveats

- **Mocking/Adapter Implementation**: Concrete adapters (`LlamaCppAdapter` and `OpenAIStyleAdapter`) and the core `InferenceEngine` are out of scope for Milestone 1. Therefore, `InferenceEngine` will not be imported in `packages/ai/__init__.py` yet, though the implementer should be prepared to add it during Milestone 4.
- **BPE Token Count Rules**: The actual implementation of `count_tokens` inside adapters will rely on the `1 token ≈ 4 characters` rule, which will be defined in the prompt/token-counting layer. The interface only defines the abstract signature.
- **Dependency Isolation**: As observed in database tests (`test_dependencies.py`), NyayaBot enforces clean package boundaries. `packages/ai` must import only from `packages.domain` and its own files, preventing circular dependencies with database or API packages.

---

## 4. Conclusion & Proposed Implementation Strategy

We recommend implementing Milestone 1 by creating the following files under `packages/ai/`:

### File 1: `packages/ai/errors.py`
```python
"""AI Exception Hierarchy for NyayaBot.

These exception classes establish a standard, unified hierarchy for all
AI reasoning and adapter errors.
"""

class AIException(Exception):
    """Base exception for all AI reasoning client wrapper violations."""
    pass


class ConfigurationError(AIException):
    """Raised when model configuration or adapter settings are invalid/missing."""
    pass


class InferenceTimeoutError(AIException):
    """Raised when a model inference request times out."""
    pass


class ContextOverflowError(AIException):
    """Raised when prompt token estimation/construction exceeds maximum token limits."""
    pass


class ResponseParsingError(AIException):
    """Raised when parsing the AI model's output (e.g. invalid JSON, missing required fields)."""
    pass


class BackendFallbackExhaustedError(AIException):
    """Raised when the inference engine has exhausted both primary and fallback adapters without success."""
    pass
```

### File 2: `packages/ai/interfaces.py`
```python
"""AI Interfaces and Schemas for NyayaBot.

Contains Pydantic V2 schemas for request and response structures,
along with the abstract base class for model adapters.
"""

from abc import ABC, abstractmethod
from typing import Optional, Dict, Any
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
    async def complete(
        self,
        prompt: str,
        schema: Optional[type[BaseModel]] = None,
        temperature: float = 0.1,
        max_tokens: int = 1024
    ) -> AIResponse:
        """Executes a sync/async raw text-completion or structured completion loop."""
        pass

    @abstractmethod
    def count_tokens(self, text: str) -> int:
        """Deterministically calculates character tokens using standard BPE approximation."""
        pass
```

### File 3: `packages/ai/__init__.py`
```python
"""NyayaBot AI Reasoning Layer — Unified, offline-first AI reasoning client wrapper."""

from packages.ai.errors import (
    AIException,
    ConfigurationError,
    InferenceTimeoutError,
    ContextOverflowError,
    ResponseParsingError,
    BackendFallbackExhaustedError,
)
from packages.ai.interfaces import (
    AIRequest,
    AIResponse,
    AIModelAdapter,
)

__all__ = [
    "AIRequest",
    "AIResponse",
    "AIModelAdapter",
    "AIException",
    "ConfigurationError",
    "InferenceTimeoutError",
    "ContextOverflowError",
    "ResponseParsingError",
    "BackendFallbackExhaustedError",
]
```

### File 4: `packages/ai/pyproject.toml`
```toml
[build-system]
requires = ["setuptools>=75"]
build-backend = "setuptools.build_meta"

[project]
name = "nyayabot-ai"
version = "1.0.0"
description = "NyayaBot AI Reasoning Layer — Unified, offline-first AI client wrapper"
requires-python = ">=3.11"
dependencies = [
    "nyayabot-domain>=1.0.0,<2.0.0",
    "pydantic>=2.0.0,<3.0.0",
    "tenacity>=8.0.0",
    "jinja2>=3.1.0",
    "requests>=2.31.0",
]

[tool.setuptools]
packages = ["packages.ai"]

[tool.setuptools.package-dir]
"packages.ai" = "."
```

---

## 5. Verification Method

### 1. Interface and Schema Unit Test
Create `packages/ai/tests/test_interfaces.py` containing the following tests to verify correctness:
```python
import unittest
from abc import ABC
from pydantic import BaseModel
from packages.ai.errors import (
    AIException,
    ConfigurationError,
    InferenceTimeoutError,
    ContextOverflowError,
    ResponseParsingError,
    BackendFallbackExhaustedError,
)
from packages.ai.interfaces import (
    AIRequest,
    AIResponse,
    AIModelAdapter,
)

class TestExceptions(unittest.TestCase):
    def test_exception_hierarchy(self):
        self.assertTrue(issubclass(AIException, Exception))
        self.assertTrue(issubclass(ConfigurationError, AIException))
        self.assertTrue(issubclass(InferenceTimeoutError, AIException))
        self.assertTrue(issubclass(ContextOverflowError, AIException))
        self.assertTrue(issubclass(ResponseParsingError, AIException))
        self.assertTrue(issubclass(BackendFallbackExhaustedError, AIException))

class TestInterfaces(unittest.TestCase):
    def test_ai_request_fields(self):
        req = AIRequest(
            case_id="case-123",
            action_context="Sample context",
            system_instruction="intake"
        )
        self.assertEqual(req.case_id, "case-123")
        self.assertEqual(req.temperature, 0.1)
        self.assertEqual(req.max_tokens, 1024)

    def test_ai_response_fields(self):
        res = AIResponse(
            raw_output="raw text",
            input_tokens_used=10,
            output_tokens_used=20,
            latency_ms=123.4
        )
        self.assertEqual(res.raw_output, "raw text")
        self.assertEqual(res.input_tokens_used, 10)
        self.assertEqual(res.output_tokens_used, 20)
        self.assertEqual(res.latency_ms, 123.4)

    def test_model_adapter_is_abstract(self):
        self.assertTrue(issubclass(AIModelAdapter, ABC))
```

### 2. Test Execution
Execute the test command from the repository root:
```bash
python -m unittest packages.ai.tests.test_interfaces -v
```

### 3. Check for Dependency Isolation
Create a dependency checker test similar to `packages/database/tests/test_dependencies.py` to assert that `packages/ai` only depends on the standard library and `packages.domain`, keeping it isolated from database persistence and framework logic.
