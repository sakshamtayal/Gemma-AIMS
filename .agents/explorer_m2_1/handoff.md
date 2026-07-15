# Handoff Report: Milestone 2 Exploration

## 1. Observation
- **O1**: In `packages/ai/interfaces.py` (lines 12–23), `AIRequest` defines `response_schema` as:
  ```python
  response_schema: Optional[type[BaseModel]] = Field(None, description="Compiled schema class expected on output.")
  ```
- **O2**: In `packages/ai/tests/test_stress.py` (lines 16–41), `test_serialization_failure_with_response_schema` currently asserts that JSON serialization fails for `AIRequest` when `response_schema` is populated:
  ```python
  # Test model_dump_json()
  # Since DummySchema is a class object, Pydantic should fail to serialize it to JSON by default.
  with self.assertRaises((PydanticSerializationError, TypeError, ValueError)):
      req.model_dump_json()
  ```
- **O3**: In `packages/ai/interfaces.py` (lines 26–34), `AIResponse` lacks constraints on token usage and latency fields:
  ```python
  raw_output: str
  parsed_proposal: Optional[Dict[str, Any]] = None
  input_tokens_used: int
  output_tokens_used: int
  matched_schema_name: Optional[str] = None
  latency_ms: float
  ```
- **O4**: In `packages/ai/tests/test_stress.py` (lines 167–180), `test_invalid_negative_tokens_and_latency` verifies that negative counts are currently accepted:
  ```python
  res = AIResponse(
      raw_output="raw",
      input_tokens_used=-10,
      output_tokens_used=-5,
      latency_ms=-100.0,
  )
  self.assertEqual(res.input_tokens_used, -10)
  self.assertEqual(res.output_tokens_used, -5)
  self.assertEqual(res.latency_ms, -100.0)
  ```
- **O5**: `docs/AI_IMPLEMENTATION_PLAN.md` (lines 103–105) describes `packages/ai/serializers.py` as:
  > "Shared translation logic between complex types. Specifically handles recursive converter helpers to serialize complex structures without calling plain outer dict casting (ensuring no MappingProxyType nested issues)."
- **O6**: `docs/AI_IMPLEMENTATION_PLAN.md` (lines 118–120) describes token budgeting and sliding window truncation for `PromptBuilder`.

---

## 2. Logic Chain
- **LC1**: Under Pydantic V2, a class object type (e.g., `type[BaseModel]`) cannot be natively serialized to a JSON string using `.model_dump_json()`, causing a serialization crash (**O2**). 
- **LC2**: Using `@field_serializer('response_schema', when_used='json')` allows us to define custom serialization behavior specifically for JSON. The custom serializer will return the class name (`schema.__name__`), preventing the crash during JSON dump, while preserving the class reference object during Python `model_dump()` so roundtrip model validation functions correctly.
- **LC3**: Metrics fields in `AIResponse` currently accept negative or empty numbers (**O4**). Decorating them with `Field(ge=0)` (for integer token counts) and `Field(ge=0.0)` (for float latency) enforces non-negative value bounds.
- **LC4**: `json.dumps()` fails to serialize `types.MappingProxyType` recursively (**O5**). Implementing recursive conversion functions `freeze_dict` (using `MappingProxyType`) and `to_serializable` (converting mapping proxies, custom types, and Pydantic models to JSON-compatible primitives) prevents nested serialization failures.
- **LC5**: Enforcing token budgets under a deterministic $1\text{ token} \approx 4\text{ characters}$ rule (**O6**) requires a sliding window approach on `history` inside `PromptBuilder.build()` to truncate history iteratively until the prompt fits within the `context_ceiling`. If the budget is violated even after complete truncation, `ContextOverflowError` must be raised.

---

## 3. Caveats
- We assume that Jinja2 system prompt templates under `packages/ai/templates/` will be structured to accept and print `action_context` and optionally `user_query` and `history`.
- In `to_serializable`, we assume Python's standard recursion depth is sufficient for the nested dictionary shapes since AI reasoning context shapes are shallow (typically $< 10$ levels deep). If deeper structures are encountered, an iterative stack-based implementation of the unfreezer can be substituted.

---

## 4. Conclusion
We recommend the following actionable implementation plan for Milestone 2:
1. **Pydantic `@field_serializer` in `interfaces.py`**: Fix the `AIRequest` serialization crash by converting `type[BaseModel]` to a string class name during JSON serialization, keeping normal python dict representation unchanged.
2. **Pydantic constraints in `interfaces.py`**: Update `AIResponse` metrics to include `ge=0` and `ge=0.0` bounds, blocking negative values and `NaN`/`Inf` latency.
3. **Recursive serializers in `serializers.py`**: Implement a recursive dictionary freezer (`freeze_dict`) using `MappingProxyType` and a recursive sanitizer (`to_serializable`) resolving nested `mappingproxy` objects and class types.
4. **Token budgeting in `prompt.py`**: Implement `PromptBuilder` with deterministic token calculation, sliding window truncation on history, and `ContextOverflowError` exception raising.

---

## 5. Verification Method
1. **Unit Tests**:
   - Run the unit tests via `python -m unittest discover -s packages/ai/tests -p "test_*.py" -v`.
   - Update existing tests in `test_stress.py` to assert that negative metrics raise `ValidationError` and that `model_dump_json()` on request with `response_schema` completes successfully.
   - Run the newly created test suites `test_serializers.py` and `test_prompt.py`.
2. **Reviewing Code**:
   - Verify that `packages/ai/serializers.py` and `packages/ai/prompt.py` contain no database, API framework, or workflow imports.
