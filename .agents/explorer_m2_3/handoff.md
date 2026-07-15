# Handoff Report: Milestone 2 Analysis (Serializers, Prompt Builder & Schema Fixes)

## 1. Observation
- **Missing Modules**: `packages/ai/serializers.py` and `packages/ai/prompt.py` do not exist.
- **Serialization Failures**:
  - `packages/ai/tests/test_stress.py` line 16-36 asserts that `AIRequest` serialization fails when `response_schema` contains a BaseModel class type.
  - `packages/ai/tests/test_stress.py` line 167 asserts that `AIResponse` accepts negative metrics (`input_tokens_used=-10`, `output_tokens_used=-5`, `latency_ms=-100.0`).
- **Domain Immutability**:
  - `packages/domain/immutability.py` uses `MappingProxyType` recursively to enforce read-only invariants.
  - `packages/database/serializers.py` uses a recursive conversion helper (`_to_json_safe`) for SQLite, but it does not support Pydantic model serialization or recursion depth limits.

## 2. Logic Chain
- **Class Serialization Crash**: Standard JSON encoders cannot serialize Python types/classes. Applying `@field_serializer("response_schema", when_used="json")` to `AIRequest` converts the class type object to its string name (`__name__`) during JSON generation, avoiding crashes.
- **Deserialization Gap**: Rebuilding `AIRequest` from JSON fails if `response_schema` is a string name instead of a class type. Traversal of `BaseModel.__subclasses__()` in a `@field_validator(mode='before')` resolves the string name back to the actual model class type, completing the serialization round-trip.
- **Nested MappingProxy Crash**: `json.dumps(dict(nested_proxy))` fails because casting only converts the top-level container. A recursive traversal utility (`to_serializable`) is required to safely cast nested proxies to standard dicts. Adding a depth counter with a limit of `100` prevents infinite recursion crashes from circular structures.
- **Prompt Token Overflows**: An offline model ceiling of 2048 tokens can be easily breached. Estimating tokens deterministically with `(len(text) + 3) // 4` and applying a sliding-window `history.pop(0)` pruning loop allows fitting the context window dynamically, throwing `ContextOverflowError` if static instructions exceed limits on zero history.
- **Invalid Metric Input**: Adding `Field(ge=0)` constraints to token fields and `Field(ge=0.0, allow_inf_nan=False)` to latency blocks invalid negative, `NaN`, or infinite values.

## 3. Caveats
- Character-based token approximation (1 token ≈ 4 characters) is a deterministic fallback. Although mandated by design constraints, it may differ slightly from actual BPE models.
- Deep nesting guard assumes a maximum depth of 100. This is extremely generous for reasoning prompts (typically $<10$ levels), but represents a safe engineering safeguard.

## 4. Conclusion
- We recommend establishing `packages/ai/serializers.py` with `freeze_dict` and `to_serializable` (containing a `max_depth` recursion guard).
- We recommend implementing `PromptBuilder` in `packages/ai/prompt.py` using Jinja2 rendering and an iterative sliding-window pruning strategy on `history`.
- We recommend modifying `packages/ai/interfaces.py` to add `response_schema` serialization/deserialization handlers, and bounds on `AIResponse` metrics.

## 5. Verification Method
- Execute the updated test suite:
  ```bash
  python -m unittest discover -s packages/ai/tests -p "test_*.py" -v
  ```
- Inspect output logs to verify that the stress test failures are resolved and metrics bounds validation triggers `ValidationError` properly.
