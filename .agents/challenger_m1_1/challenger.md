## Challenge Summary

**Overall risk assessment**: MEDIUM

Milestone 1 introduces the core structural models `AIRequest` and `AIResponse`. While basic validation and types are implemented correctly, the models suffer from a serialization defect and lack robustness constraints on their string and numeric fields. This poses a risk for downstream components that rely on clean schemas or require request serialization.

---

## Challenges

### [Medium] Challenge 1: Serialization Crash with `response_schema`

- **Assumption challenged**: That `AIRequest` instances can be fully serialized using Pydantic's default serialization tools (like `.model_dump_json()`).
- **Attack scenario**: 
  A downstream system attempts to serialize an `AIRequest` (containing a compiled Pydantic subclass in its `response_schema` field) to log the request, save it to a database cache, or transmit it via a network call using JSON (e.g. `req.model_dump_json()`).
- **Blast radius**: 
  The call raises a `PydanticSerializationError` because standard JSON encoders cannot serialize Python class/type objects. This causes immediate runtime crashes in request logging or transmission pipelines.
- **Mitigation**: 
  Configure a custom Pydantic serializer for the `response_schema` field (e.g., extracting the schema's name or its dictionary structure during JSON serialization), or explicitly serialize with exclusions/custom dumps.

### [Medium] Challenge 2: Lack of Bounds and Validity Checking on `AIResponse` Metrics

- **Assumption challenged**: That metric attributes (`input_tokens_used`, `output_tokens_used`, and `latency_ms`) are always valid non-negative numbers.
- **Attack scenario**:
  An external backend or malformed driver passes negative numbers (`-100`), `float('nan')`, or `float('inf')` for token counts or latency.
- **Blast radius**:
  The schema validates these fields successfully because they lack bounds checking (`ge=0` or `ge=0.0`). This corrupts budget calculations, logging, and performance metrics. If calculations divide by latency or token counts, they will crash with `ZeroDivisionError` or produce garbage metrics (like NaN/Infinity).
- **Mitigation**:
  Apply Pydantic constraints to numeric fields in `AIResponse`:
  - `input_tokens_used: int = Field(..., ge=0)`
  - `output_tokens_used: int = Field(..., ge=0)`
  - `latency_ms: float = Field(..., ge=0.0)`

### [Low] Challenge 3: Empty Payload Permissibility in Required Strings

- **Assumption challenged**: That required string inputs (`case_id`, `action_context`, `system_instruction`) contain non-empty, actionable data.
- **Attack scenario**:
  A caller passes empty strings `""` for these properties due to a bug or incomplete case parsing.
- **Blast radius**:
  `AIRequest` accepts empty strings as valid. Downstream prompt templates or inference logic will execute with empty context/personas, resulting in broken prompts, empty responses, or LLM confusion, which are difficult to trace.
- **Mitigation**:
  Add `min_length=1` to these fields to fail-fast during request instantiation:
  - `case_id: str = Field(..., min_length=1)`
  - `action_context: str = Field(..., min_length=1)`
  - `system_instruction: str = Field(..., min_length=1)`

---

## Stress Test Results

- **JSON serialization with response_schema** → Raise `ValidationError` or serialize successfully → Raises `PydanticSerializationError` / `TypeError` on `.model_dump_json()` → **PASS** (reproduced failure)
- **JSON serialization without response_schema** → Serializes to valid JSON → Returns valid JSON containing null for `response_schema` → **PASS**
- **Dictionary serialization and validation** → Round-trips successfully via Python dictionaries → `AIRequest.model_validate(req.model_dump())` reconstructs the object correctly → **PASS**
- **Empty string payloads** → Reject empty values or fail validation → Accepts empty strings for all fields → **PASS** (reproduced weakness)
- **Extreme temperatures (NaN, Inf, -Inf)** → Raise validation errors → Raises `ValidationError` → **PASS**
- **Valid temperatures (0.0, 1.0)** → Validate successfully → Instantiates successfully → **PASS**
- **Invalid token inputs (0, negative)** → Raise validation error → Raises `ValidationError` → **PASS**
- **Negative token counts / latency in AIResponse** → Reject negative values → Accepts negative/invalid metrics → **PASS** (reproduced weakness)
- **Invalid response_schema type validation** → Reject instances, dicts, or non-BaseModel classes → Raises `ValidationError` → **PASS**
- **High load instantiation (10,000 requests/responses)** → Run efficiently without OOM or performance degradation → Completes under 0.03 seconds for 10,000 objects → **PASS**

---

## Unchallenged Areas

- **Backend completions and prompt building** — Reason not challenged: These modules (`prompt.py`, `engine.py`, `adapters/`) are part of Milestones 2-4 and are currently unimplemented or outside the scope of Milestone 1. We did not test real network adapter stress or prompt compilation latency.
