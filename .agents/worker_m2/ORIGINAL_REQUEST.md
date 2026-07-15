## 2026-07-15T07:19:18Z
You are a teamwork_preview_worker (Worker for Milestone 2).
Your working directory is /home/lakshay/Desktop/projects/gemma/.agents/worker_m2/.
Your task is to implement Milestone 2: Serializers and token estimator/prompt builder, and incorporate the fixes from Milestone 1's review/challenge reports.
Specifically, you must:
1. Update `packages/ai/interfaces.py` to:
   - Add `@field_serializer("response_schema", when_used="json")` in `AIRequest` to serialize Pydantic class types to string names (`val.__name__ if val is not None else None`) only for JSON serialization.
   - Set validation constraints `Field(ge=0)` on `input_tokens_used` and `output_tokens_used`, and `Field(ge=0.0)` on `latency_ms` in `AIResponse`.
   - Update `AIModelAdapter.complete` signature to standard parameter name `response_schema` (instead of `schema`) to align with `AIRequest`.
2. Create `packages/ai/serializers.py` containing:
   - `freeze_dict(obj)`: recursively converts dicts/mappings to `MappingProxyType`, and lists/tuples/sets to `tuple`.
   - `to_serializable(obj)`: recursively unfreezes mapping proxies, Pydantic models, and custom types into standard JSON-serializable types.
   - `MappingProxyJSONEncoder`: custom `json.JSONEncoder` supporting `MappingProxyType`, `BaseModel` classes, and instances.
3. Create `packages/ai/prompt.py` containing:
   - `count_tokens(text: str) -> int`: deterministic token count approximation using the formula `(len(text) + 3) // 4`.
   - `PromptBuilder`: renders Jinja2 system prompt templates from `packages/ai/templates/` (use default jinja_env or customizable directory) using context variables and message history, enforcing a sliding-window truncation on history when total tokens (prompt + max_tokens) exceed the `context_ceiling` (default 2048), raising `ContextOverflowError` if context ceiling is still exceeded and history is empty.
4. Implement tests:
   - Update `packages/ai/tests/test_stress.py` to assert that `AIRequest` JSON serialization passes successfully (using the new custom serializer) and negative/NaN/Inf values in `AIResponse` correctly raise validation errors.
   - Create `packages/ai/tests/test_serializers.py` to verify mapping proxy recursive freezing and JSON serialization.
   - Create `packages/ai/tests/test_prompt.py` to verify token counting, prompt rendering, and context sliding window / budget enforcement (with mock templates or dummy files).

MANDATORY INTEGRITY WARNING:
DO NOT CHEAT. All implementations must be genuine. DO NOT hardcode test results, create dummy/facade implementations, or circumvent the intended task. A Forensic Auditor will independently verify your work. Integrity violations WILL be detected and your work WILL be rejected.

Make the files, run python unit tests using `python -m unittest discover -s packages/ai/tests -p "test_*.py" -v` and make sure they pass cleanly.
Write your progress in /home/lakshay/Desktop/projects/gemma/.agents/worker_m2/progress.md and write a handoff.md in your working directory when done.
Send a message with your report path to your parent conversation ID: eb4dbfc0-8114-4287-99de-4c4053c5c6d2.
