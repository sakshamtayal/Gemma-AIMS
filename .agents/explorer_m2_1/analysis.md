# Milestone 2 Exploration Report: Serializers, Prompt Builders, and Schema Fixes

## 1. Executive Summary
This report analyzes the requirements for implementing Milestone 2 (`serializers.py` and `prompt.py`) and addressing the custom serialization and validation issues highlighted in Milestone 1. 

Key recommendations:
- **`serializers.py`**: Implement a recursive mapping-freezer (`freeze_dict`) using `types.MappingProxyType` and a corresponding recursive serialization sanitizer (`to_serializable`) to ensure nested mapping proxies and Pydantic models serialize to JSON cleanly.
- **`prompt.py`**: Create a `PromptBuilder` that renders Jinja2 system instructions (from `packages/ai/templates/`) using context variables and history, applies a deterministic token approximation ($1\text{ token} \approx 4\text{ characters}$), and implements an iterative sliding-window truncation on history, throwing `ContextOverflowError` if the budget is breached.
- **`AIRequest.response_schema` Fix**: Add a custom field serializer using `@field_serializer('response_schema', when_used='json')` to serialize Pydantic class types to string names without disrupting dict-based validation roundtrips.
- **`AIResponse` Metrics Fix**: Constrain `input_tokens_used`, `output_tokens_used`, and `latency_ms` to non-negative values using `Field(ge=0)` or `Field(ge=0.0)`.

---

## 2. Analysis of Serializer Layer (`packages/ai/serializers.py`)

### 2.1 The MappingProxy serialization crash
In Python, `types.MappingProxyType` is a read-only dictionary wrapper. Python's standard `json.dumps()` cannot serialize `MappingProxyType` objects directly, raising:
`TypeError: Object of type mappingproxy is not JSON serializable`
To prevent nested `mappingproxy` objects from causing serialization crashes when data is dumped, we must implement recursive encoders/decoders.

### 2.2 Deeply Nested Shapes and Pydantic Models
The serialization helper must recursively walk arbitrary Python structures (dicts, lists, custom objects).
- **Pydantic Models**: If a `BaseModel` instance is encountered, we can call `model.model_dump(mode='json')` to retrieve a JSON-compatible Python dict. However, since the dictionary could contain nested custom types, we must pass it recursively through the unfreezer.
- **Deeply Nested Shapes**: A standard recursive function is simple and highly performant. For extremely deep structures (thousands of levels), recursion could trigger Python's recursion limit. However, AI reasoning contexts are structurally shallow (typically $< 10$ levels deep). Therefore, a clean recursive implementation is both safe and readable.

### 2.3 Proposed Implementation for `packages/ai/serializers.py`

#### A. Recursive Dict-Freezer (Encoder to Frozen)
Converts standard dictionaries/mappings and lists recursively to `MappingProxyType` and `tuple` to make the structure completely read-only.
```python
from types import MappingProxyType
from typing import Any, Mapping

def freeze_dict(obj: Any) -> Any:
    """Recursively converts dictionaries and mappings to MappingProxyType, and lists to tuples."""
    if isinstance(obj, Mapping):
        return MappingProxyType({k: freeze_dict(v) for k, v in obj.items()})
    elif isinstance(obj, (list, tuple, set)):
        return tuple(freeze_dict(x) for x in obj)
    return obj
```

#### B. Recursive Serializable Converter (Decoder / Unfreezer)
Recursively converts mapping proxies, Pydantic models, and custom types into standard serializable structures (dicts, lists, primitives).
```python
from typing import Any, Mapping
from pydantic import BaseModel

def to_serializable(obj: Any) -> Any:
    """Recursively converts mapping proxies, Pydantic models, and types into standard JSON-serializable formats."""
    if isinstance(obj, BaseModel):
        return to_serializable(obj.model_dump(mode='json'))
    elif isinstance(obj, Mapping):
        return {str(k): to_serializable(v) for k, v in obj.items()}
    elif isinstance(obj, (list, tuple, set)):
        return [to_serializable(x) for x in obj]
    elif isinstance(obj, type) and issubclass(obj, BaseModel):
        return obj.__name__
    return obj
```

#### C. Custom JSON Encoder
We can implement a custom encoder subclassing `json.JSONEncoder` for easy integration with standard library calls:
```python
import json
from types import MappingProxyType
from pydantic import BaseModel

class MappingProxyJSONEncoder(json.JSONEncoder):
    """Custom JSON encoder supporting MappingProxyType, BaseModel classes, and BaseModel instances."""
    def default(self, obj: Any) -> Any:
        if isinstance(obj, MappingProxyType):
            return dict(obj)
        if isinstance(obj, BaseModel):
            return obj.model_dump(mode='json')
        if isinstance(obj, type) and issubclass(obj, BaseModel):
            return obj.__name__
        try:
            return super().default(obj)
        except TypeError:
            return to_serializable(obj)
```

---

## 3. Analysis of Prompt Builder & Budgeting (`packages/ai/prompt.py`)

### 3.1 PromptBuilder Responsibilities
`PromptBuilder` is responsible for loading the Jinja2 system prompt templates from `packages/ai/templates/` (e.g. `intake.j2`, `planner.j2`, `synthesizer.j2`, `drafter.j2`) and assembling the prompt using variables from `AIRequest` (especially `action_context` and `user_query`).

### 3.2 Token Counting Rules
Since tokenizers can be slow and heavyweight, we enforce a deterministic token approximation rule:
$$\text{Tokens} = \lceil\text{Characters} / 4\rceil$$
In Python, this is implemented cleanly with integer arithmetic as:
```python
def count_tokens(text: str) -> int:
    """Deterministically calculates character tokens using standard BPE approximation (1 token ≈ 4 chars)."""
    return (len(text) + 3) // 4
```

### 3.3 Sliding Window Truncation & Budget Limits
Model architectures run under hard context window constraints (e.g., a 2048-token context ceiling on ultra-compact models). The budget is calculated as:
$$\text{Total Required} = \text{Input Prompt Tokens} + \text{AIRequest.max\_tokens}$$
If `Total Required` exceeds the context ceiling (e.g., 2048 tokens), we apply a **sliding window truncation** on the message/interaction history:
1. Initialize the prompt with the complete conversation history.
2. Calculate the required token count.
3. If it exceeds the ceiling and history is not empty, discard the oldest history entry and rebuild.
4. If it still exceeds the ceiling and history is empty, raise `ContextOverflowError`.

### 3.4 Proposed Implementation for `packages/ai/prompt.py`

```python
import os
from typing import List, Dict, Optional
from jinja2 import Environment, FileSystemLoader, TemplateNotFound
from packages.ai.errors import ContextOverflowError, ConfigurationError
from packages.ai.interfaces import AIRequest

# Initialize standard Jinja2 Environment targeting the templates/ folder
TEMPLATES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")
jinja_env = Environment(
    loader=FileSystemLoader(TEMPLATES_DIR),
    autoescape=False
)

def count_tokens(text: str) -> int:
    """Calculates characters-to-tokens (1 token ≈ 4 characters)."""
    return (len(text) + 3) // 4

class PromptBuilder:
    """Renders prompt templates and enforces context windows via sliding-window history truncation."""

    def __init__(self, templates_dir: Optional[str] = None, context_ceiling: int = 2048):
        self.context_ceiling = context_ceiling
        self.env = Environment(loader=FileSystemLoader(templates_dir), autoescape=False) if templates_dir else jinja_env

    def get_template(self, template_name: str):
        """Loads Jinja2 template from environment."""
        filename = template_name if template_name.endswith(".j2") else f"{template_name}.j2"
        try:
            return self.env.get_template(filename)
        except TemplateNotFound:
            raise ConfigurationError(f"Prompt template '{filename}' not found.")

    def build(self, request: AIRequest, history: Optional[List[Dict[str, str]]] = None) -> str:
        """Assembles the final prompt, applying a sliding window on history to satisfy the context ceiling."""
        template = self.get_template(request.system_instruction)
        history_list = list(history) if history else []

        while True:
            # Render templates using variables
            rendered_system = template.render(
                action_context=request.action_context,
                user_query=request.user_query
            )
            
            prompt_parts = [rendered_system]
            
            if history_list:
                history_str = "\n".join(
                    f"{msg.get('role', 'user').capitalize()}: {msg.get('content', '')}"
                    for msg in history_list
                )
                prompt_parts.append("\nHistory of interactions:\n" + history_str)
                
            if request.user_query:
                prompt_parts.append(f"\nUser Query: {request.user_query}")
                
            prompt = "\n".join(prompt_parts)
            
            # Verify budget limits
            input_tokens = count_tokens(prompt)
            total_required = input_tokens + request.max_tokens
            
            if total_required <= self.context_ceiling:
                return prompt
                
            if not history_list:
                raise ContextOverflowError(
                    f"Context ceiling of {self.context_ceiling} exceeded. "
                    f"Required: {total_required} tokens (Input: {input_tokens}, Max Output: {request.max_tokens})."
                )
                
            # Slide window: discard the oldest historical message and retry
            history_list.pop(0)
```

---

## 4. Fixes for Milestone 1 Review / Challenge Reports

### 4.1 Custom Serializer for `response_schema` in `AIRequest`
- **The Issue**: `response_schema` accepts `type[BaseModel]` (a Python class object). When `model_dump_json()` is called on an `AIRequest`, Pydantic V2 fails to serialize the class metadata, resulting in a serialization crash.
- **The Fix**: Add `@field_serializer('response_schema', when_used='json')` to the `AIRequest` class in `packages/ai/interfaces.py`. Setting `when_used='json'` ensures the serializer only applies during JSON serialization (converting the type to a JSON-serializable string like its class name), while regular python dict dumps (`model_dump()`) keep the class reference intact for roundtrip validation.
- **Proposed Code Change**:
  ```python
  from pydantic import field_serializer
  
  # Inside AIRequest:
  @field_serializer("response_schema", when_used="json")
  def serialize_response_schema(self, response_schema: Optional[type[BaseModel]]) -> Optional[str]:
      return response_schema.__name__ if response_schema is not None else None
  ```
- **Test Adjustment**: Update `test_serialization_failure_with_response_schema` in `test_stress.py` to assert that `model_dump_json()` completes successfully (instead of asserting that it raises a serialization error).

### 4.2 Bounds and Constraints for `AIResponse` Metrics
- **The Issue**: Metrics like `input_tokens_used`, `output_tokens_used`, and `latency_ms` are currently unconstrained in `AIResponse`, allowing invalid negative numbers, `NaN`, or `Infinity`.
- **The Fix**: Decorate these fields in `AIResponse` using `Field(ge=0)` and `Field(ge=0.0)`.
- **Proposed Code Change**:
  ```python
  class AIResponse(BaseModel):
      raw_output: str
      parsed_proposal: Optional[Dict[str, Any]] = None
      input_tokens_used: int = Field(ge=0, description="Number of tokens consumed in input.")
      output_tokens_used: int = Field(ge=0, description="Number of tokens generated in output.")
      matched_schema_name: Optional[str] = None
      latency_ms: float = Field(ge=0.0, description="Inference latency in milliseconds.")
  ```
- **Test Adjustment**: Update `test_invalid_negative_tokens_and_latency` in `test_stress.py` to verify that passing negative numbers to these fields raises a Pydantic `ValidationError`. Update `test_latency_nan_and_inf` to assert that `ValidationError` is raised for `NaN` and `Inf` latency (since `NaN >= 0` is false, and infinite latency should be blocked).

---

## 5. Verification Plan

1. **Serializer Verification**:
   - Create `packages/ai/tests/test_serializers.py` containing tests like `test_recursive_mapping_proxy_serialization`.
   - Assert that deeply nested dictionaries containing `MappingProxyType` serialize correctly to dicts and JSON without raising errors.
   - Assert that `freeze_dict` correctly turns all nested dictionaries/mappings into read-only `MappingProxyType`.

2. **Prompt Builder Verification**:
   - Create `packages/ai/tests/test_prompt.py` containing tests like `test_prompt_builder_budget_enforcement`.
   - Setup dummy templates (e.g. `intake.j2`) and assert that prompts render variables correctly.
   - Verify that token counts follow the $1\text{ token} \approx 4\text{ characters}$ ceiling division rule.
   - Verify that if context size overflows the ceiling (e.g., 2048), history is recursively truncated.
   - Verify that if history is exhausted and the prompt still exceeds the ceiling, `ContextOverflowError` is raised.

3. **Schema Fixes Verification**:
   - Run the updated test suite using `python -m unittest discover -s packages/ai/tests -p "test_*.py" -v`.
   - Verify that all schema-related test cases in `test_stress.py` pass cleanly.
