# Milestone 2 Exploration Report: Serializers, Prompt Builders, and Schema Fixes

## 1. Executive Summary
This report analyzes the requirements for implementing Milestone 2 (`packages/ai/serializers.py` and `packages/ai/prompt.py`) and addresses the custom serialization and validation issues highlighted in Milestone 1's review/challenge reports.

### Key Recommendations:
1. **Recursive Dict Serializers (`serializers.py`)**:
   - Implement `freeze_dict(obj)` to recursively wrap standard dicts/mappings into `types.MappingProxyType` and iterables into tuples.
   - Implement `to_serializable(obj, max_depth=100)` to recursively convert `MappingProxyType`, Pydantic models (both instances and class types), datetime, enums, and sets into standard JSON-serializable primitives.
   - Include a recursion depth check to guard against stack overflows / circular reference crashes.
2. **Prompt Builder & Token Budgeting (`prompt.py`)**:
   - Implement a deterministic token estimation function: $\text{Tokens} = \lceil\text{Characters} / 4\rceil$, implemented via integer arithmetic `(len(text) + 3) // 4` or `math.ceil(len(text) / 4)`.
   - Implement a `PromptBuilder` that compiles system templates using Jinja2 and performs an iterative sliding-window truncation on history.
   - Raise `ContextOverflowError` prior to execution if the static prompt components or the truncated prompt (with zero history) still exceed the context ceiling.
3. **`AIRequest.response_schema` Fix**:
   - Add `@field_serializer('response_schema', when_used='json')` to serialize the class to its name string.
   - Add `@field_validator('response_schema', mode='before')` to resolve the class name string back to the actual Pydantic model type during deserialization using subclass traversal.
4. **`AIResponse` Metrics Bounds Fix**:
   - Apply `Field(ge=0)` on token counts and `Field(ge=0.0, allow_inf_nan=False)` on latency to reject negative, infinite, or `NaN` metrics.

---

## 2. Analysis of Serializer Layer (`packages/ai/serializers.py`)

### 2.1 The MappingProxy Serialization Crash
The domain model utilizes recursively frozen objects to enforce safety, resulting in nested `MappingProxyType` attributes. Python's standard `json.dumps()` raises a `TypeError` when it encounters `MappingProxyType`:
```
TypeError: Object of type mappingproxy is not JSON serializable
```
A shallow cast `dict(mapping_proxy)` only converts the top-level container, leaving nested mapping proxies untouched and vulnerable to serialization failure. To address this, we must recursively sanitize nested objects.

### 2.2 Deep Nesting and Circular Reference Guard
Reasoning structures are typically shallow ($< 10$ levels deep), but to achieve SRE-grade safety and avoid stack overflows (`RecursionError`) from malicious inputs or circular references, the recursive traversal must enforce a `max_depth` check (default `100`), raising a `ValueError` if breached.

### 2.3 Proposed Implementation for `packages/ai/serializers.py`

#### A. Recursive Dict-Freezer (Encoder to Frozen)
Converts standard dictionaries and lists recursively into read-only mappings (`MappingProxyType`) and tuples to preserve the domain's immutability contract.
```python
from types import MappingProxyType
from typing import Any, Mapping

def freeze_dict(obj: Any) -> Any:
    """Recursively converts dictionaries and mappings to MappingProxyType, and lists to tuples."""
    if isinstance(obj, Mapping):
        return MappingProxyType({k: freeze_dict(v) for k, v in obj.items()})
    elif isinstance(obj, (list, tuple, set, frozenset)):
        return tuple(freeze_dict(x) for x in obj)
    return obj
```

#### B. Recursive Serializable Converter (Decoder / Unfreezer)
Recursively converts mapping proxies, Pydantic models (instances and types), datetime, enums, and other non-JSON types into standard JSON-serializable primitives.
```python
from datetime import datetime
from enum import Enum
from types import MappingProxyType
from typing import Any, Mapping
from pydantic import BaseModel

def to_serializable(obj: Any, max_depth: int = 100, current_depth: int = 0) -> Any:
    """Recursively converts mapping proxies, Pydantic models, and types to JSON-safe primitives.
    
    Raises:
        ValueError: If recursion depth exceeds max_depth.
    """
    if current_depth > max_depth:
        raise ValueError(f"Max serialization depth of {max_depth} exceeded (possible circular reference).")

    if obj is None or isinstance(obj, (str, int, float, bool)):
        return obj
        
    if isinstance(obj, datetime):
        return obj.isoformat()
        
    if isinstance(obj, Enum):
        return obj.value

    if isinstance(obj, BaseModel):
        return to_json_safe_dict(obj.model_dump(), max_depth, current_depth + 1)

    if isinstance(obj, type) and issubclass(obj, BaseModel):
        return obj.__name__

    if isinstance(obj, (MappingProxyType, dict, Mapping)):
        return {
            str(k): to_serializable(v, max_depth, current_depth + 1)
            for k, v in obj.items()
        }

    if isinstance(obj, (list, tuple, set, frozenset)):
        return [to_serializable(x, max_depth, current_depth + 1) for x in obj]

    return str(obj)
```

---

## 3. Analysis of Prompt Builder & Budgeting (`packages/ai/prompt.py`)

### 3.1 Token Counting Rules
To keep the AI package lightweight and free of native BPE tokenizers (like `tiktoken`), token counts are estimated deterministically using character counts:
$$\text{Tokens} = \lceil\text{Characters} / 4\rceil$$
In Python, this is implemented efficiently via integer ceiling division:
```python
def count_tokens(text: str) -> int:
    """Calculates character tokens using BPE approximation (1 token ≈ 4 characters)."""
    if not text:
        return 0
    return (len(text) + 3) // 4
```

### 3.2 sliding Window Truncation & Budget Limits
Model inference operates under hard context window ceilings (e.g. 2048 tokens). The sliding window truncation behaves as follows:
1. **Validation**: Check if `request.max_tokens >= context_ceiling`. If so, raise `ContextOverflowError` immediately.
2. **Initialization**: Create a copy of the interaction `history` list.
3. **Iterative Compilation**:
   - Render the system template (loaded via Jinja2 from `packages/ai/templates/`) using variables (`action_context`, `user_query`, `history`).
   - Calculate prompt tokens using `count_tokens(prompt)`.
   - Calculate `total_required = prompt_tokens + request.max_tokens`.
   - If `total_required <= context_ceiling`, return the rendered prompt.
   - If `total_required > context_ceiling`:
     - If history is not empty, pop the oldest message (`history.pop(0)`) and repeat step 3.
     - If history is empty, raise `ContextOverflowError`.

### 3.3 Proposed Implementation for `packages/ai/prompt.py`

```python
import os
from typing import List, Dict, Optional
from jinja2 import Environment, FileSystemLoader, TemplateNotFound
from packages.ai.errors import ContextOverflowError, ConfigurationError
from packages.ai.interfaces import AIRequest

TEMPLATES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")
jinja_env = Environment(
    loader=FileSystemLoader(TEMPLATES_DIR),
    autoescape=False
)

def count_tokens(text: str) -> int:
    """Estimates token count (1 token ≈ 4 characters)."""
    if not text:
        return 0
    return (len(text) + 3) // 4

class PromptBuilder:
    """Compiles prompt templates and enforces budget constraints via history pruning."""

    def __init__(self, templates_dir: Optional[str] = None):
        self.env = Environment(
            loader=FileSystemLoader(templates_dir),
            autoescape=False
        ) if templates_dir else jinja_env

    def build_prompt(
        self,
        request: AIRequest,
        history: Optional[List[Dict[str, str]]] = None,
        context_ceiling: int = 2048
    ) -> str:
        """Assembles prompt and dynamically slides history window to fit ceiling budget."""
        if request.max_tokens >= context_ceiling:
            raise ContextOverflowError(
                f"Requested max_tokens ({request.max_tokens}) "
                f"exceeds or equals the context ceiling ({context_ceiling})."
            )

        try:
            # Assumes system templates are named e.g. "intake.j2", "planner.j2", etc.
            template_name = request.system_instruction
            if not template_name.endswith(".j2"):
                template_name = f"{template_name}.j2"
            template = self.env.get_template(template_name)
        except TemplateNotFound:
            raise ConfigurationError(f"System template '{request.system_instruction}' not found.")

        history_window = list(history) if history else []

        while True:
            prompt = template.render(
                action_context=request.action_context,
                user_query=request.user_query,
                history=history_window
            )

            prompt_tokens = count_tokens(prompt)
            total_required = prompt_tokens + request.max_tokens

            if total_required <= context_ceiling:
                return prompt

            if history_window:
                # Discard oldest message (slide window) and retry
                history_window.pop(0)
            else:
                # Zero history but still overflows the ceiling
                raise ContextOverflowError(
                    f"Required context size of {total_required} tokens (Input: {prompt_tokens}, "
                    f"Max Output: {request.max_tokens}) exceeds ceiling ({context_ceiling})."
                )
```

---

## 4. Fixes for Milestone 1 Review / Challenge Reports

### 4.1 Custom Serializer and Validator for `response_schema` in `AIRequest`
- **The Issue**: Populating `response_schema` with a custom Pydantic subclass type causes `req.model_dump_json()` to raise a serialization error because Python class objects are not natively JSON-serializable by Pydantic V2.
- **Consensus & Resolution**: 
  - Apply `@field_serializer('response_schema', when_used='json')` to serialize the class to its name string. Using `when_used='json'` ensures `model_dump()` keeps the class type intact (preserving Python-to-Python assignments), while `model_dump_json()` replaces the class type with a string representation.
  - To enable complete round-trip deserialization, implement `@field_validator('response_schema', mode='before')` to resolve the class name string back into the actual class type by traversing `BaseModel.__subclasses__()` recursively.

#### Recommended Changes to `packages/ai/interfaces.py`:
```python
from pydantic import BaseModel, Field, ConfigDict, field_serializer, field_validator
from typing import Optional, Any

# Inside AIRequest:
class AIRequest(BaseModel):
    # ... existing fields ...
    response_schema: Optional[type[BaseModel]] = Field(None, description="Compiled schema class expected on output.")

    @field_serializer("response_schema", when_used="json")
    def serialize_schema(self, v: Optional[type[BaseModel]]) -> Optional[str]:
        return v.__name__ if v else None

    @field_validator("response_schema", mode="before")
    @classmethod
    def validate_schema(cls, v: Any) -> Any:
        if isinstance(v, str):
            # Find subclass recursively to resolve class name to type
            def find_subclass(parent: type[BaseModel], name: str) -> Optional[type[BaseModel]]:
                for sub in parent.__subclasses__():
                    if sub.__name__ == name:
                        return sub
                    res = find_subclass(sub, name)
                    if res:
                        return res
                return None
            resolved = find_subclass(BaseModel, v)
            if resolved:
                return resolved
            raise ValueError(f"Could not resolve response_schema class name: '{v}'")
        return v
```

### 4.2 Bounds/Constraints for `AIResponse` Metrics
- **The Issue**: `AIResponse` currently accepts invalid negative values for tokens used and latency, and accepts `NaN` or `inf` values for latency.
- **Consensus & Resolution**: Apply `ge=0` to integer fields and `ge=0.0, allow_inf_nan=False` to `latency_ms` to reject these values.

#### Recommended Changes to `packages/ai/interfaces.py`:
```python
class AIResponse(BaseModel):
    """A completely normalized, schema-validated reasoning output and action payload."""

    raw_output: str
    parsed_proposal: Optional[Dict[str, Any]] = None
    input_tokens_used: int = Field(ge=0, description="Tokens used by input prompt.")
    output_tokens_used: int = Field(ge=0, description="Tokens generated in response.")
    matched_schema_name: Optional[str] = None
    latency_ms: float = Field(ge=0.0, allow_inf_nan=False, description="Inference latency in ms.")
```

---

## 5. Synthesis of Explorer Findings

| Aspect | Explorer 1 Proposal | Explorer 2 Proposal | Reconciled Resolution |
| --- | --- | --- | --- |
| **Token Estimation** | `(len(text) + 3) // 4` | `math.ceil(len(text) / 4)` | Equivalent math. Choose the integer division for zero-dependency speed, or ceil for readability. |
| **Nesting Guard** | Not explicitly addressed | `max_depth=100` depth check | Adopt `max_depth` checks to prevent stack overflow/circular reference hazards. |
| **Serializer Format** | Custom `json.JSONEncoder` | Helper `to_json_safe` | Implement `to_serializable` helper + custom `JSONEncoder` wrapper for seamless integration. |
| **Serialization Failure** | Fails JSON dump natively | Fails JSON dump natively | Apply `@field_serializer(when_used='json')` to serialize subclass to name. |
| **Deserialization Gap** | Not addressed | Not addressed | Solve using recursive `BaseModel.__subclasses__()` traversal in a `before` field validator. |
| **Inf / NaN Latency** | Asserts NaN/Inf are accepted | Proposes `allow_inf_nan=False` | Block `NaN` and `Inf` latencies using `allow_inf_nan=False` constraints. |

---

## 6. Verification Plan

1. **Serializer Verification (`test_serializers.py`)**:
   - Write tests passing nested `MappingProxyType` values and verify they convert to standard JSON strings.
   - Write tests passing circular references and verify they raise `ValueError` at depth.
   - Verify `freeze_dict` correctly turns dictionary items into read-only mappings.
2. **Prompt Builder Verification (`test_prompt.py`)**:
   - Create tests using Jinja2 files in a temporary directory to verify rendering.
   - Test sliding-window history truncation by confirming older messages are dropped sequentially.
   - Assert `ContextOverflowError` is raised if static inputs exceed the context ceiling.
3. **Schema Fixes Verification (`test_stress.py`)**:
   - Update `test_serialization_failure_with_response_schema` to verify `model_dump_json()` now succeeds.
   - Add verification that loading from JSON string successfully deserializes `"DummySchema"` back to `DummySchema` type.
   - Update `test_invalid_negative_tokens_and_latency` to assert that `ValidationError` is raised.
