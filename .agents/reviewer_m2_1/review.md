# Review Report — Milestone 2 Review

## Quality Review Summary

**Verdict**: REQUEST_CHANGES

The implementation of the AI package displays a well-structured approach to abstracting model adapters, prompt builders with sliding-window history truncation, and custom encoders. However, there are critical JSON serialization bugs that cause hard crashes (ValueError: Circular reference) when processing `bytes` or standard Python types, along with token estimation gaps for non-English text.

---

## Findings

### [Critical] Finding 1: Circular reference crash on `bytes` serialization
- **What**: Serializing structures containing `bytes` causes a circular reference crash instead of producing valid JSON or raising a proper `TypeError`.
- **Where**: `packages/ai/serializers.py` in `to_serializable` (lines 19, 34) and `MappingProxyJSONEncoder` (line 43).
- **Why**: `to_serializable` checks `isinstance(obj, (str, bytes))` and returns `obj` as-is. Since `bytes` is not natively serializable by Python's standard `json.dumps`, the encoder catches the `TypeError`, calls `to_serializable` (which returns the same `bytes` object), and re-attempts encoding, leading to `ValueError: Circular reference detected`.
- **Suggestion**: Decode `bytes` to string (e.g. `obj.decode('utf-8', errors='replace')`) or convert them to hex/base64 representation inside `to_serializable` so that they become JSON-serializable.

### [Critical] Finding 2: Circular reference crash on type/class objects of non-BaseModel classes
- **What**: Serializing non-BaseModel class types (such as `int`, `dict`, or custom classes) causes a circular reference crash.
- **Where**: `packages/ai/serializers.py` in `to_serializable` (lines 30, 40).
- **Why**: `to_serializable` only serializes classes that are subclasses of `BaseModel`. For all other type/class objects, it falls through and returns the class object itself. The custom `MappingProxyJSONEncoder` repeatedly attempts to encode the type object, triggering `ValueError: Circular reference detected`.
- **Suggestion**: Convert non-BaseModel types/classes to their string names (e.g. `obj.__name__`), or raise a `TypeError` rather than returning the class object itself.

### [Major] Finding 3: Token count underestimation for non-English text
- **What**: The deterministic token approximation formula underestimates token counts for Devanagari/Hindi text.
- **Where**: `packages/ai/prompt.py` in `count_tokens` (line 13).
- **Why**: The approximation formula `(len(text) + 3) // 4` assumes approximately 4 characters per token (typical for English). In Devanagari/Hindi and other non-ASCII scripts, token density is much higher (often near or above 1 token per character). Underestimating token counts leads to a false sense of safety regarding the context ceiling, causing the model backend to fail with actual context overflow errors.
- **Suggestion**: Implement a character-set check (e.g., detecting non-ASCII characters) and use a more conservative multiplier (e.g., 1 token per character) for non-English strings.

### [Minor] Finding 4: Empty string allowance in required fields
- **What**: `case_id` and `system_instruction` in `AIRequest` accept empty strings `""`.
- **Where**: `packages/ai/interfaces.py` (lines 17, 19).
- **Why**: While type-annotated as `str`, they lack `Field(min_length=1)`. An empty `system_instruction` will fail at runtime during template loading because `""` is not a valid template path, throwing a `ConfigurationError`. An empty `case_id` will break case history tracking.
- **Suggestion**: Add `min_length=1` to these field definitions to enforce non-empty requirements during validation.

---

## Verified Claims

- **AI exception hierarchy correctness** -> Verified via `python -m unittest packages/ai/tests/test_interfaces.py` -> **PASS**
- **AIRequest constraints and validation** -> Verified via `python -m unittest packages/ai/tests/test_interfaces.py` -> **PASS**
- **AIModelAdapter interface enforcement** -> Verified via `python -m unittest packages/ai/tests/test_interfaces.py` -> **PASS**
- **Package boundary checks** -> Verified via `test_ai_depends_only_on_domain_and_stdlib_and_allowed_libs` -> **PASS** (AI package correctly isolates from database/api and depends only on domain/stdlib/approved libs).
- **Performance Stress Tests** -> Verified via `test_bulk_creation_performance` -> **PASS** (Instantiating 10,000 AIRequests/AIResponses completed under 0.03 seconds).

---

## Coverage Gaps
- **Template loading constraints** — risk level: Low — There is no verification of path traversal risks if `system_instruction` contains parent directory traversal sequences (e.g. `../../secret`). Recommendation: Sanitize or validate that `system_instruction` does not contain directory traversal characters.

---

## Adversarial Challenge Report

### Overall Risk Assessment: HIGH

Due to the circular reference crashes on common types (`bytes`, arbitrary class objects) and the potential context ceiling breaches for Hindi/Devanagari cases, the risk of runtime crashes in production is high.

## Challenges

### [High] Challenge 1: Infinite recursion / circular reference detection on serializing bytes
- **Assumption challenged**: That returning an object unchanged in `to_serializable` is safe if it doesn't match any transformation criteria.
- **Attack scenario**: A domain entity includes a binary hash or signature (stored as `bytes`) in `parsed_proposal`. Serializing this payload to JSON causes the application worker to crash with `ValueError: Circular reference detected`.
- **Blast radius**: Halts request processing and crashes worker threads.
- **Mitigation**: Update `to_serializable` to decode `bytes` or convert them to base64.

### [Medium] Challenge 2: Underestimation of non-ASCII token counts
- **Assumption challenged**: That `(len(text) + 3) // 4` is a universally safe token count approximation.
- **Attack scenario**: A case with Hindi intake notes is processed. The character count is 800, which evaluates to 200 estimated tokens. In reality, the Hindi text is tokenized into 600 tokens. The combined tokens exceed the LLM context limit, causing a model error during inference.
- **Blast radius**: Model request failure on non-English cases, leading to service disruption.
- **Mitigation**: Detect non-ASCII text and adjust the token estimation multiplier dynamically.

---

## Stress Test Results

- **Deep nested dict parsing** -> `parsed_proposal` with 1000 nested levels -> **PASS** (Handled successfully without recursion errors).
- **Large string inputs** -> 10MB strings passed to `AIRequest` -> **PASS** (Handled successfully, validating that memory is not exhausted during model instantiation).
- **Bytes serialization** -> `json.dumps(b'hello')` -> **FAIL** (`ValueError: Circular reference detected`).
- **Non-BaseModel type serialization** -> `json.dumps(int)` -> **FAIL** (`ValueError: Circular reference detected`).
