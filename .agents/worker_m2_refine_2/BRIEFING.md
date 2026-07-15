# BRIEFING — 2026-07-15T13:00:12+05:30

## Mission
Fix the issues identified in the Milestone 2 review of the AI package.

## 🔒 My Identity
- Archetype: teamwork_preview_worker
- Roles: implementer, qa, specialist
- Working directory: /home/lakshay/Desktop/projects/gemma/.agents/worker_m2_refine_2/
- Original parent: eb4dbfc0-8114-4287-99de-4c4053c5c6d2
- Milestone: Milestone 2 Refinement

## 🔒 Key Constraints
- Fixes must be genuine, no hardcoding, no dummy/facade implementations.
- All tests must pass cleanly.
- Keep agent metadata inside the `.agents/` folder. Do not place source code/tests/data files there.
- Use explicit send_message back to parent when done.

## Current Parent
- Conversation ID: eb4dbfc0-8114-4287-99de-4c4053c5c6d2
- Updated: not yet

## Task Summary
- **What to build**: Fix 10 review items:
  1. Decode `bytes` serialization in `to_serializable` using utf-8 replacement.
  2. Return `obj.__name__` for class type objects of non-BaseModel classes.
  3. Correct non-ASCII token counting to count 1 token per character.
  4. Ensure `case_id`, `system_instruction`, and `action_context` in `AIRequest` require `min_length=1`.
  5. Add path traversal risk check in `PromptBuilder.get_template`.
  6. Support `response_schema` string class name deserialization back to Python class.
  7. Prevent circular reference crash in `MappingProxyJSONEncoder.default()`.
  8. Update `PromptBuilder` history detection heuristic to pass mock dict/object instead of string.
  9. Add `PromptBuilder` formatting fallback for objects with role/content properties.
  10. Prevent/handle `PermissionError` or avoid calling `os.makedirs` for default template dirs.
  11. Add/update tests in `test_serializers.py`, `test_prompt.py`, and `test_stress.py`.
- **Success criteria**: All tests pass, genuine implementation, complete handoff.md, message sent to parent.
- **Interface contracts**: `packages/ai/interfaces.py`, `packages/ai/serializers.py`, `packages/ai/prompt.py`.
- **Code layout**: Source in packages/ai/, tests in packages/ai/tests/.

## Key Decisions Made
- [TBD]

## Artifact Index
- [TBD]
