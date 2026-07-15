# Project: NyayaBot Workflow Orchestrator (`packages/workflow`)

## Architecture
- `packages/workflow` serves as the central coordination brain, executing a Bounded Observe-Act State Machine (ReAct loop orchestrator) within deterministic `Case` states.
- It coordinates: AI inference (`packages/ai`), database persistence (`packages/database`), citation check and security guardrails (`packages/shieldai`), and statutory context retrieval (`packages/rag`).
- Integrates with the transaction model (`packages/database`) to commit all Case mutations, timeline events, and audit logs atomically.

## Milestones
| # | Name | Scope | Dependencies | Status |
|---|---|---|-------------|--------|
| 1 | Scaffold and Configuration | Initialize folder, define package structure, custom exception hierarchy (`errors.py`), and default parameters (`config.py`). | None | PLANNED |
| 2 | State Machine and Loop Detector | Implement `WorkflowStateMachine` for valid lifecycle transitions and `LoopDetector` to prevent runaway infinite tool actions. | Milestone 1 | PLANNED |
| 3 | Tool Registry and Protocol Base | Establish `Tool` protocol, `ToolResult`, and `ToolRegistry` for registering and dispatching capabilities. | Milestone 1 | PLANNED |
| 4 | Tool Implementations (The 8 Tools) | Implement statutory search, user inquiry, templates drafting (Notice, RTI, Complaint), citation verification, and loop termination. | Milestone 3 | PLANNED |
| 5 | Planner and AI Synthesis | Build `WorkflowPlanner` to project Case context into `AIRequest` templates, parse structured GBNF, and handle token budgets. | Milestone 1 | PLANNED |
| 6 | Orchestrator and ReAct Loop | Implement `WorkflowOrchestrator` to execute the full ReAct loop, call ShieldAI/RAG, run transactions, and recover state. | Milestones 2, 4, 5 | PLANNED |
| 7 | End-to-End Test Suite Pass | Verify passing of E2E test suite (Tiers 1-4) and adversarial coverage hardening (Tier 5). | Milestone 6 | PLANNED |

## Interface Contracts
### packages/workflow ↔ packages/database
- Workflow coordinates repository commits using transaction boundaries via UnitOfWork or `case_repo.commit()`.
- Reads `Case` aggregate root, related `Timeline` and `AuditEvent` list to reconstruct ReAct context.

### packages/workflow ↔ packages/ai
- Calls `InferenceEngine.complete` to generate structured tool actions.
- Uses `PromptBuilder` to format instructions without hardcoding prompt strings.

### packages/workflow ↔ packages/shieldai
- Calls `InputGuard` to validate inputs before inference.
- Calls `IntermediateGuard` and `OutputGuard` to validate tool outputs and check safety.

### packages/workflow ↔ packages/rag
- Calls RAG search services for law and judgment searches.

## Code Layout
- `packages/workflow/__init__.py`: Public API exports (Orchestrator, Planner, ToolRegistry, etc.)
- `packages/workflow/errors.py`: Exception classes.
- `packages/workflow/config.py`: Default execution parameters.
- `packages/workflow/state_machine.py`: Lifecycle transition checks.
- `packages/workflow/loop_detector.py`: Execution repetition checks.
- `packages/workflow/tool_registry.py`: Brokerage and parameter validation of tools.
- `packages/workflow/tools/base.py`: Base class/protocol for tools.
- `packages/workflow/tools/*.py`: Concrete implementations of the 8 tools.
- `packages/workflow/planner.py`: Case state-to-LLM planning and schema mapping.
- `packages/workflow/orchestrator.py`: Main ReAct loop controller and transaction supervisor.
