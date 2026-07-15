# Project: NyayaBot AI Engine Abstraction Layer

## Architecture
- **packages/ai**: Unified, model-agnostic, offline-first AI reasoning client wrapper.
- **Data Flow**: `AIRequest` containing Case state and system instructions is processed by `PromptBuilder`, checked for token budget limits, and then completed via the `InferenceEngine` (which selects/retries between `LlamaCppAdapter` and `OpenAIStyleAdapter`). Structured `AIResponse` is returned.

## Milestones
| # | Name | Scope | Dependencies | Status |
|---|---|---|-------------|--------|
| 1 | Abstraction layer structures and schemas | Create exceptions (`errors.py`) and schemas/adapters interface (`interfaces.py`). | None | DONE |
| 2 | Serializers and token/prompt builder | Implement proxy mapping serialization (`serializers.py`) and `PromptBuilder` (`prompt.py`) with budgeting. | Milestone 1 | IN_PROGRESS |
| 3 | Jinja templates and adapters | Create system prompt templates under `templates/` and implement `LlamaCppAdapter` and `OpenAIStyleAdapter` under `adapters/`. | Milestone 2 | PLANNED |
| 4 | Inference engine and packaging | Implement `InferenceEngine` fallback logic in `engine.py`, export public interface in `__init__.py`, and define `pyproject.toml`. | Milestone 3 | PLANNED |
| 5 | Test verification | Implement complete test suite (`packages/ai/tests/`) and confirm all tests pass cleanly. | Milestone 4 | PLANNED |

## Interface Contracts
### packages/ai ↔ Caller (NyayaBot components)
- `InferenceEngine.complete(request: AIRequest) -> AIResponse`
- Public exceptions raised: `AIException` and descendants.
- `AIModelAdapter.complete(...) -> AIResponse`
- `AIModelAdapter.count_tokens(text: str) -> int`

## Code Layout
- `packages/ai/errors.py`: Exception classes.
- `packages/ai/interfaces.py`: AIRequest, AIResponse, and AIModelAdapter.
- `packages/ai/serializers.py`: Serialization helpers for dict-freezer.
- `packages/ai/prompt.py`: PromptBuilder and token budget enforcement.
- `packages/ai/templates/`: Jinja2 worker system templates.
- `packages/ai/adapters/`: LlamaCppAdapter and OpenAIStyleAdapter.
- `packages/ai/engine.py`: InferenceEngine with fallback mapping.
- `packages/ai/__init__.py`: Package exports.
- `packages/ai/pyproject.toml`: Dependency tracking.
