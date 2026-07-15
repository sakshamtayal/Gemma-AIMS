# Milestone 2 Exploration Report: Serializers, Prompt Builder & Milestone 1 Fixes

This report outlines the read-only investigation, architectural design, and implementation strategies for Milestone 2, along with the mitigation design for the issues highlighted in Milestone 1's audit reports.

---

## 1. Deep Analysis of `packages/ai/serializers.py`

### 1.1 The `mappingproxy` Serialization Crash
In Python, `types.MappingProxyType` is a read-only wrapper around a dictionary, heavily utilized in the NyayaBot domain layer to enforce value graph immutability. 
However, Python's native `json.dumps()` does not serialize `MappingProxyType`, raising:
`TypeError: Object of type mappingproxy is not JSON serializable`

Simply converting a mapping proxy via `dict(mapping_proxy)` only resolves the top-level collection. Any nested fields that are also recursively frozen mappings remain as `MappingProxyType`, causing a serialization crash.

### 1.2 Proposed Serialization Strategy
To prevent crashes, `packages/ai/serializers.py` must contain a recursive serializer that walks dictionary-like structures and sanitizes them into JSON-safe Python primitives.

#### Key Serializer Requirements:
1. **Recursion & Nesting:** Recursively detect instances of `MappingProxyType`, `dict`, or `collections.abc.Mapping` and convert them into plain standard Python dictionaries.
2. **Pydantic Model Serialization:**
   - **Model Instances:** If a Pydantic `BaseModel` instance is encountered, we call `.model_dump()` to extract its fields as a Python structure, which is then recursively processed.
   - **Model Class Types:** If a Pydantic subclass type itself (e.g. `response_schema`) is encountered, we serialize it as a string representing its class name (`obj.__name__`) to avoid crash hazards.
3. **Deep Nesting Guard:** To avoid Python recursion limit crashes (`RecursionError`) on extremely nested shapes, a maximum traversal depth constraint (e.g., `max_depth=100`) should be checked. If exceeded, the serializer should raise a `ValueError`.
4. **General JSON-Safe Fallbacks:** Convert `datetime` to ISO 8601 strings, `Enum` to their values, and `frozenset`/`set`/`tuple` to lists.

### 1.3 Recommended Implementation Design for `serializers.py`

```python
import json
from datetime import datetime
from enum import Enum
from types import MappingProxyType
from typing import Any, Mapping
from pydantic import BaseModel
from packages.domain.immutability import freeze_mapping

def to_json_safe(obj: Any, max_depth: int = 100, current_depth: int = 0) -> Any:
    """Recursively converts objects to JSON-serializable primitives, protecting against mapping proxies."""
    if current_depth > max_depth:
        raise ValueError(
            f"Max depth of {max_depth} reached during serialization. Possible circular reference."
        )
    
    # Primitives and None
    if obj is None or isinstance(obj, (str, int, float, bool)):
        return obj
    
    # Datetime to ISO-8601 string
    if isinstance(obj, datetime):
        return obj.isoformat()
        
    # Enums to their raw value
    if isinstance(obj, Enum):
        return obj.value
        
    # Pydantic BaseModel instances
    if isinstance(obj, BaseModel):
        return to_json_safe(obj.model_dump(), max_depth, current_depth + 1)
        
    # Pydantic BaseModel Class Type
    if isinstance(obj, type) and issubclass(obj, BaseModel):
        return obj.__name__
        
    # MappingProxyType, Dict, or any Mapping
    if isinstance(obj, (MappingProxyType, dict, Mapping)):
        return {
            str(k): to_json_safe(v, max_depth, current_depth + 1)
            for k, v in obj.items()
        }
        
    # Iterable Collections (tuple, list, set, frozenset)
    if isinstance(obj, (list, tuple, set, frozenset)):
        return [to_json_safe(item, max_depth, current_depth + 1) for item in obj]
        
    # Safe Fallback to string representation to avoid crash
    return str(obj)

def serialize_to_json(obj: Any) -> str:
    """Serializes complex nested structures (including MappingProxyType) safely to a JSON string."""
    safe_obj = to_json_safe(obj)
    return json.dumps(safe_obj, ensure_ascii=False)

def deserialize_to_frozen_mapping(json_str: str) -> Mapping[str, Any]:
    """Deserializes JSON to a recursively frozen MappingProxyType to preserve immutability."""
    if not json_str or not json_str.strip():
        return freeze_mapping({})
    plain = json.loads(json_str)
    return freeze_mapping(plain)
```

---

## 2. Deep Analysis of `packages/ai/prompt.py`

### 2.1 Character-to-Token Count Rule
To keep the AI package self-contained and free from massive native binary tokenizers (like `tiktoken` or `sentencepiece`), a deterministic rule is established:
`1 token ≈ 4 characters`

To prevent budget underestimation, character counts are rounded up to the nearest token:
`tokens = math.ceil(len(text) / 4)`

### 2.2 Template Loading (Jinja2)
`PromptBuilder` loads text prompt templates from the package directory `/packages/ai/templates/`.
We load them via Jinja2's `FileSystemLoader` and parse worker instruction variables (`action_context`, `user_query`, `history`).

### 2.3 Budget Enforcement & Sliding Window Algorithm
For ultra-compact offline models, context windows are small (e.g. 2048 tokens).
The prompt builder must enforce budget checks BEFORE calling model inference:

$$\text{Available Input Budget} = \text{Context Ceiling} - \text{Request max\_tokens}$$

If the static components (rendered instructions + context + user query + schema description) exceed the `Available Input Budget` even with **zero** history, it is mathematically impossible to process the request within limits. The prompt builder must immediately raise a `ContextOverflowError`.

If history is present and the total prompt size exceeds the `Context Ceiling`, a **sliding window** is applied:
1. Initialize the history window with the full conversation history.
2. Render the template with the current history window.
3. Compute `total_tokens = prompt_tokens + request.max_tokens`.
4. If `total_tokens <= context_ceiling`, return the rendered prompt.
5. Else, if history window is not empty, discard the oldest message (first item) and repeat from Step 2.
6. Else (history is empty and still overflowed), raise `ContextOverflowError`.

### 2.4 Recommended PromptBuilder Design

```python
import os
import math
from typing import List, Dict, Optional
from jinja2 import Environment, FileSystemLoader, select_autoescape
from packages.ai.interfaces import AIRequest
from packages.ai.errors import ContextOverflowError

def count_tokens(text: str) -> int:
    """Deterministically estimates token count using standard BPE character approximation."""
    if not text:
        return 0
    return math.ceil(len(text) / 4)

class PromptBuilder:
    """Orchestrates system instruction compilation and sliding-window token budgeting."""
    
    def __init__(self, templates_dir: Optional[str] = None):
        if templates_dir is None:
            templates_dir = os.path.join(os.path.dirname(__file__), "templates")
        self.env = Environment(
            loader=FileSystemLoader(templates_dir),
            autoescape=select_autoescape()
        )

    def build_prompt(
        self,
        request: AIRequest,
        history: Optional[List[Dict[str, str]]] = None,
        context_ceiling: int = 2048
    ) -> str:
        """Constructs system prompt and dynamically prunes history to enforce budget limits."""
        if request.max_tokens >= context_ceiling:
            raise ContextOverflowError(
                f"Requested response max_tokens ({request.max_tokens}) "
                f"exceeds total context ceiling ({context_ceiling})."
            )
            
        try:
            template = self.env.get_template(f"{request.system_instruction}.j2")
        except Exception as e:
            from packages.ai.errors import ConfigurationError
            raise ConfigurationError(
                f"Failed to load prompt template for instruction '{request.system_instruction}': {e}"
            )
            
        history_window = list(history) if history else []
        
        while True:
            # Render the prompt with the current history window state
            rendered = template.render(
                action_context=request.action_context,
                user_query=request.user_query,
                history=history_window
            )
            
            prompt_tokens = count_tokens(rendered)
            total_tokens = prompt_tokens + request.max_tokens
            
            if total_tokens <= context_ceiling:
                return rendered
                
            # Budget breached, try pruning oldest history message
            if history_window:
                history_window.pop(0)
            else:
                # Still overflowing after removing all history!
                raise ContextOverflowError(
                    f"Prompt size {total_tokens} tokens (prompt {prompt_tokens} + response {request.max_tokens}) "
                    f"exceeds the context ceiling of {context_ceiling} tokens."
                )
```

---

## 3. Resolving Milestone 1 Review Issues

### 3.1 Custom Serializer for `response_schema` in `AIRequest`
* **Issue:** Assigning a Pydantic model subclass type (e.g. `DummySchema`) to `response_schema` raises a `TypeError` during `model_dump_json()` because class types are not JSON-serializable by default in Pydantic V2.
* **Solution:** Apply Pydantic V2's `@field_serializer` with `when_used='json'` to return the class name during JSON serialization, while keeping the actual type class reference intact in Python memory dumps (`model_dump()`).

#### Implementation in `packages/ai/interfaces.py`:
```python
from pydantic import BaseModel, Field, ConfigDict, field_serializer
from typing import Optional

class AIRequest(BaseModel):
    # ... other fields ...
    response_schema: Optional[type[BaseModel]] = Field(None, description="Compiled schema class expected on output.")

    @field_serializer("response_schema", when_used="json")
    def serialize_response_schema(self, val: Optional[type[BaseModel]]) -> Optional[str]:
        if val is None:
            return None
        return val.__name__
```

### 3.2 Constraints on `AIResponse` Metrics
* **Issue:** `AIResponse` currently accepts negative values for `input_tokens_used`, `output_tokens_used`, and `latency_ms`, as well as `NaN` or `inf` values for latency.
* **Solution:** Restrict integer fields with a lower-bound constraint `ge=0` and float fields with `ge=0.0` and `allow_inf_nan=False`.

#### Implementation in `packages/ai/interfaces.py`:
```python
class AIResponse(BaseModel):
    """A completely normalized, schema-validated reasoning output and action payload."""

    raw_output: str
    parsed_proposal: Optional[Dict[str, Any]] = None
    input_tokens_used: int = Field(..., ge=0, description="Tokens used by input prompt.")
    output_tokens_used: int = Field(..., ge=0, description="Tokens generated in response.")
    matched_schema_name: Optional[str] = None
    latency_ms: float = Field(..., ge=0.0, allow_inf_nan=False, description="Inference latency in ms.")
```

### 3.3 Test Updates (`packages/ai/tests/test_stress.py`)
To align the test suite with the new constraints, the assertions in `TestAIResponseStress` must expect `ValidationError` on negative inputs, `NaN`, and `inf`:

```python
    def test_invalid_negative_tokens_and_latency(self):
        """Check that negative token counts and negative latencies are rejected."""
        with self.assertRaises(ValidationError):
            AIResponse(
                raw_output="raw",
                input_tokens_used=-10,
                output_tokens_used=-5,
                latency_ms=-100.0,
            )

    def test_latency_nan_and_inf(self):
        """Check that NaN and Inf latencies are rejected."""
        with self.assertRaises(ValidationError):
            AIResponse(
                raw_output="raw",
                input_tokens_used=10,
                output_tokens_used=5,
                latency_ms=float('nan'),
            )

        with self.assertRaises(ValidationError):
            AIResponse(
                raw_output="raw",
                input_tokens_used=10,
                output_tokens_used=5,
                latency_ms=float('inf'),
            )
```
