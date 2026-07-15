# Scope: packages/workflow Implementation

## Architecture
- `packages/workflow` is the ReAct loop orchestrator for NyayaBot.
- Bounded Observe-Act State Machine coordinating down-stream libraries (`packages/domain`, `packages/database`, `packages/ai`, `packages/rag`, `packages/shieldai`).
- Enforces Case state transitions and coordinates database commits atomically.

## Milestones
| # | Name | Scope | Dependencies | Status |
|---|---|---|-------------|--------|
| 1 | Scaffold and Configuration | Initialize `packages/workflow`, `errors.py`, `config.py`, `pyproject.toml`, and basic tests. | None | DONE |
| 2 | State Machine and Loop Detector | Implement `WorkflowStateMachine` and `LoopDetector` with unit tests. | Milestone 1 | DONE |
| 3 | Tool Registry and Protocol Base | Establish `Tool` protocol, `ToolResult`, and `ToolRegistry` with unit tests. | Milestone 1 | DONE |
| 4 | Tool Implementations (The 8 Tools) | Implement `search_laws`, `search_judgments`, `ask_user`, `draft_notice`, `draft_rti`, `draft_complaint`, `verify_citation`, and `terminate`. | Milestone 3 | PLANNED |
| 5 | Planner and AI Synthesis | Build `WorkflowPlanner` utilizing `packages/ai` templates, adapters, and prompt builder. | Milestone 1 | PLANNED |
| 6 | Orchestrator and ReAct Loop | Implement `WorkflowOrchestrator` to run the observe-act loop with ShieldAI/RAG/Database. | Milestones 2, 4, 5 | PLANNED |
| 7 | End-to-End Test Suite Pass | Verify passing of all workflow unit tests, E2E test suite, and adversarial testing. | Milestone 6 | PLANNED |
