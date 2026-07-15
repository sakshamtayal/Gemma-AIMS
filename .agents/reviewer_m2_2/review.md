# Review Report: Milestone 2 Implementation

## Part 1: Quality Review

**Verdict**: REQUEST_CHANGES

### Findings

#### [Critical] Finding 1: AIRequest Deserialization Failure
- **What**: `AIRequest` objects cannot be deserialized from JSON using `model_validate_json()` when a `response_schema` is present.
- **Where**: `packages/ai/interfaces.py:25-27`
- **Why**: During JSON serialization, `serialize_response_schema` converts the `response_schema` class (e.g. `DummySchema`) to its string name (`"DummySchema"`). When deserializing back from JSON, Pydantic tries to validate the string `"DummySchema"` against `Optional[type[BaseModel]]`. Since a string is not a Python type object, Pydantic raises a `ValidationError` (`needs_python_object`). This breaks JSON round-trip compatibility, which is critical for message brokers, database persistence, and API operations.
- **Suggestion**: Implement a custom deserializer or Pydantic custom validator using `BeforeValidator` or `model_validator` to resolve schema names back into class objects (e.g. by maintaining a registry or using a dynamic look-up dictionary of allowed schemas), or store/serialize the schema differently.

#### [Major] Finding 2: MappingProxyJSONEncoder Circular Reference Crash
- **What**: The custom `MappingProxyJSONEncoder` raises `ValueError: Circular reference detected` when encoding `bytes` or non-BaseModel types.
- **Where**: `packages/ai/serializers.py:43-60` and `packages/ai/serializers.py:26-40`
- **Why**: If a type is not natively serializable (like `bytes` or standard Python classes like `int`), `super().default(obj)` throws a `TypeError`. The encoder catches this and calls `to_serializable(obj)`. However, `to_serializable` returns the original object unmodified for `bytes` or standard classes. When `default()` returns the same non-serializable object back to Python's JSON encoder, the encoder tries to re-encode it, detects that it has encountered the same object ID, and aborts with a circular reference error.
- **Suggestion**: Ensure `to_serializable` converts `bytes` to a string (e.g. base64 or utf-8 decoded string) and classes to string names. Additionally, `MappingProxyJSONEncoder.default` should raise a clean `TypeError` instead of returning the object if it remains un-serializable.

#### [Major] Finding 3: Fragility in PromptBuilder History Detection
- **What**: The history detection heuristic in `PromptBuilder.render` fails to detect that a template renders history if the template checks attributes of the history objects (e.g. `msg.role`).
- **Where**: `packages/ai/prompt.py:74-77`
- **Why**: The code renders the template once with `history=["DUMMY_HISTORY_MARKER"]` and once with `history=[]`. If the template iterates over `history` but has conditional logic like `{% if msg.role == 'user' %}`, the string `"DUMMY_HISTORY_MARKER"` has no `role` attribute, so the condition evaluates to `False`. The rendered output matches the empty history output, meaning `template_renders_history` is falsely evaluated as `False`. The builder then fallbacks to appending standard formatted history to the end of the prompt, bypassing and breaking the template's custom formatting.
- **Suggestion**: Instead of a plain string `"DUMMY_HISTORY_MARKER"`, pass a mock object or dictionary that satisfies the common attributes of history messages (e.g. `{"role": "user", "content": "DUMMY"}`).

#### [Major] Finding 4: Write Operations in Package Directory
- **What**: The constructor of `PromptBuilder` attempts to write directory paths using `os.makedirs` within the package installation folder.
- **Where**: `packages/ai/prompt.py:24-25`
- **Why**: If the default `template_dir` (pointing to `packages/ai/templates`) doesn't exist, the constructor runs `os.makedirs(template_dir, exist_ok=True)`. When installed in read-only python package directories (standard in Docker, Lambda, and production systems), this will raise a `PermissionError` and crash the application.
- **Suggestion**: Do not run `os.makedirs` on import or default initialization inside the package directory, or handle permission errors gracefully, or assume the templates directory is shipped pre-created/packaged.

#### [Minor] Finding 5: ChatMessage Object Formatting Fallback
- **What**: `PromptBuilder.format_history` does not handle Pydantic/dataclass-based ChatMessage objects.
- **Where**: `packages/ai/prompt.py:30-43`
- **Why**: It checks if messages are `dict` or `tuple`. If a standard Pydantic model representation of a chat message is passed, it falls through to `str(msg)` which prints raw model dumps, resulting in poorly structured prompts.
- **Suggestion**: Check for objects containing `role` and `content` attributes, or check if the object is a Pydantic model (`BaseModel`) and parse it accordingly.

---

### Verified Claims

- **Claim**: The package boundaries are isolated from other NyayaBot components.
  - **Verified via**: `TestAIPackageBoundaries` in `test_interfaces.py` and visual inspection.
  - **Result**: PASS (imports are strictly limited to stdlib, pydantic, jinja2, and allowed domain layers).
- **Claim**: The package provides an ABC interface for model adapters.
  - **Verified via**: `TestAIModelAdapter` in `test_interfaces.py`.
  - **Result**: PASS (abstract methods are correctly enforced).

---

### Coverage Gaps

- None. The existing unit tests are comprehensive and test validation and adapter structures well. However, they did not test JSON deserialization roundtripping or serializing bytes/unsupported types, which allowed the critical bugs to slip through.

---

### Unverified Items

- None. All major claims and components were verified using script execution and codebase inspections.

---
---

## Part 2: Adversarial Review

**Overall risk assessment**: HIGH

### Challenges

#### [Critical] Challenge 1: JSON Serialization / Deserialization Incompatibility
- **Assumption challenged**: Pydantic's `@field_serializer` is sufficient to support schema validation across JSON boundaries.
- **Attack scenario**: A Celery worker, message broker, or API endpoint receives a serialized `AIRequest` payload and calls `AIRequest.model_validate_json(payload)` to parse it.
- **Blast radius**: The application crashes with a validation error on the `response_schema` field because it cannot resolve the string `"DummySchema"` back into the actual class type.
- **Mitigation**: Introduce a custom JSON deserializer or validation hook that converts schema strings back into class types.

#### [High] Challenge 2: JSON Encoder Cascading Failure on Bytes/Classes
- **Assumption challenged**: The custom `MappingProxyJSONEncoder` gracefully handles unsupported types by falling back to standard JSON serialization errors.
- **Attack scenario**: A dictionary containing a `bytes` key or an unsupported class type is passed to `json.dumps(..., cls=MappingProxyJSONEncoder)`.
- **Blast radius**: The execution crashes with `ValueError: Circular reference detected` instead of a clean, traceable `TypeError`. This can obfuscate logging and make debugging difficult.
- **Mitigation**: Raise a explicit `TypeError` inside the encoder if `to_serializable` returns the same object.

#### [Medium] Challenge 3: Broken Prompt Layouts due to Heuristic Check
- **Assumption challenged**: A simple string comparison of empty vs single dummy history renders is sufficient to identify if a Jinja2 template is history-aware.
- **Attack scenario**: A template has whitespace trim control (`{%- ... -%}`) and inspects the `role` of history elements.
- **Blast radius**: The heuristic fails, forcing the template to fall back to the default history formatting. As a result, the history is printed twice or formatted incorrectly at the end of the text.
- **Mitigation**: Use a mock dictionary structure for the dummy marker.

---

### Stress Test Results

- **Scenario 1**: Deserializing serialized `AIRequest` with a response schema.
  - **Expected behavior**: JSON string parsed back to `AIRequest` instance successfully.
  - **Actual behavior**: ValidationError: `needs_python_object` error raised.
  - **Result**: FAIL.
- **Scenario 2**: Serializing a dict containing `bytes` key using `MappingProxyJSONEncoder`.
  - **Expected behavior**: Raises `TypeError: Object of type bytes is not JSON serializable`.
  - **Actual behavior**: Raises `ValueError: Circular reference detected`.
  - **Result**: FAIL.
- **Scenario 3**: Checking history-rendering templates with strict property validation.
  - **Expected behavior**: History formatting matches template definition.
  - **Actual behavior**: History formatting defaults to fallback layout.
  - **Result**: FAIL.
