## 2026-07-15T07:23:38Z
You are a teamwork_preview_worker (Worker 3, refining Milestone 2).
Your working directory is /home/lakshay/Desktop/projects/gemma/.agents/worker_m2_refine/.
Your task is to fix the issues identified in the Milestone 2 review:
1. Circular reference crash on `bytes` serialization in `packages/ai/serializers.py`:
   - In `to_serializable(obj)`, if `isinstance(obj, bytes)`, decode it using `obj.decode('utf-8', errors='replace')` to make it JSON serializable.
2. Circular reference crash on type/class objects of non-BaseModel classes in `packages/ai/serializers.py`:
   - In `to_serializable(obj)`, if `isinstance(obj, type)`, return `obj.__name__`.
3. Token count underestimation for non-English/non-ASCII text in `packages/ai/prompt.py`:
   - In `count_tokens(text: str)`, check if `text.isascii()` is True. If so, use `(len(text) + 3) // 4`. If False, return `len(text)` (1 token per character for non-ASCII).
4. Empty string allowance in required fields in `packages/ai/interfaces.py`:
   - Update `case_id`, `system_instruction`, and `action_context` in `AIRequest` to use `Field(..., min_length=1)`.
5. Path traversal risk in `PromptBuilder.get_template` in `packages/ai/prompt.py`:
   - Ensure that if `template_name` contains parent directory traversal sequences (like `..`, `/`, `\\`), it raises `ConfigurationError`.
6. Update/create tests in `packages/ai/tests/test_serializers.py`, `test_prompt.py`, and `test_stress.py` to cover these scenarios (e.g., testing bytes serialization, type object serialization, non-ASCII token counting, and empty field validation errors).

MANDATORY INTEGRITY WARNING:
DO NOT CHEAT. All implementations must be genuine. DO NOT hardcode test results, create dummy/facade implementations, or circumvent the intended task. A Forensic Auditor will independently verify your work. Integrity violations WILL be detected and your work WILL be rejected.

Make the files, run python unit tests using `python -m unittest discover -s packages/ai/tests -p "test_*.py" -v` and make sure they pass cleanly.
Write your progress in /home/lakshay/Desktop/projects/gemma/.agents/worker_m2_refine/progress.md and write a handoff.md in your working directory when done.
Send a message with your report path to your parent conversation ID: eb4dbfc0-8114-4287-99de-4c4053c5c6d2.

## 2026-07-15T07:23:49Z
Additional critical and major findings from Reviewer 2:
1. **AIRequest Deserialization Failure**: When `model_validate_json()` or `model_validate()` receives a string name for `response_schema` (e.g., during JSON roundtrips), resolve it back to the Python class type. You can implement a classmethod validator/lookup helper in `interfaces.py` that recursively searches `BaseModel.__subclasses__()` to find a subclass whose `__name__` matches the string, and return it.
2. **MappingProxyJSONEncoder TypeError Handling**: In `MappingProxyJSONEncoder.default()`, if `to_serializable(obj)` returns the same non-primitive object (preventing serialization) or if it fails, raise a clean `TypeError` instead of allowing a circular reference crash.
3. **PromptBuilder History Detection Heuristic**: In `PromptBuilder`, when executing the template heuristic check, pass a mock dictionary (or object) like `{"role": "user", "content": "DUMMY_HISTORY_MARKER"}` rather than a plain string `"DUMMY_HISTORY_MARKER"` to satisfy property accesses in templates (e.g., `msg.role`).
4. **PromptBuilder formatting fallback for objects**: In history formatting, check if the message is a Pydantic `BaseModel` or generic object containing `role` and `content` attributes, and format it properly (rather than just using `str(msg)`).
5. **Directory Creation in PromptBuilder**: Avoid calling `os.makedirs` for default internal templates directories, or catch `PermissionError` gracefully to prevent crashes when run in read-only package environments.
