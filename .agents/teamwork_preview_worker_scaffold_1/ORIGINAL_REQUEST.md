## 2026-07-15T08:46:37Z
You are Worker 1. Your working directory is: /home/lakshay/Desktop/projects/gemma/.agents/teamwork_preview_worker_scaffold_1/
Your parent conversation ID is ce5c9ead-e19a-4536-8d76-a53b7af7416b.

Objective:
Implement Milestone 1 (Scaffold and Configuration) of `packages/workflow`.

Requirements:
1. Create the directories:
   - packages/workflow
   - packages/workflow/tools
   - packages/workflow/tests
2. Create packages/workflow/pyproject.toml with this content:
```toml
[build-system]
requires = ["setuptools>=75"]
build-backend = "setuptools.build_meta"

[project]
name = "nyayabot-workflow"
version = "1.0.0"
description = "NyayaBot Workflow Orchestrator — Central coordination and ReAct loop engine"
requires-python = ">=3.11"
dependencies = [
    "nyayabot-domain>=1.0.0,<2.0.0",
    "nyayabot-database>=1.0.0,<2.0.0",
    "nyayabot-ai>=1.0.0,<2.0.0",
    "nyayabot-rag>=1.0.0,<2.0.0",
    "nyayabot-shieldai>=1.0.0,<2.0.0",
]

[tool.setuptools]
packages = ["packages.workflow"]

[tool.setuptools.package-dir]
"packages.workflow" = "."
```
3. Create packages/workflow/errors.py defining the exception hierarchy:
   - Base exception: `WorkflowException(Exception)`
   - Configuration: `ConfigurationError(WorkflowException)`
   - State Machine: `StateMachineError(WorkflowException)` and subclasses `InvalidStateTransitionError(StateMachineError)`, `StateRecoveryError(StateMachineError)`
   - Loop Detection: `LoopDetectionError(WorkflowException)` and subclasses `RunawayLoopError(LoopDetectionError)`, `MaxStepsExceededError(LoopDetectionError)`
   - Tool Error: `ToolError(WorkflowException)` and subclasses `ToolRegistrationError(ToolError)`, `ToolExecutionError(ToolError)`, `ToolNotFoundError(ToolExecutionError)`, `ToolParameterError(ToolExecutionError)`, `ToolTimeoutError(ToolExecutionError)`
   - Planner Error: `PlannerError(WorkflowException)` and subclasses `PromptFormattingError(PlannerError)`, `ActionParsingError(PlannerError)`, `ProposalParsingError(PlannerError)`
   - Execution limits: `ExecutionLimitError(WorkflowException)` and subclasses `TimeoutError(ExecutionLimitError)`
4. Create packages/workflow/config.py with the `WorkflowConfig` dataclass:
```python
from dataclasses import dataclass

@dataclass
class WorkflowConfig:
    max_steps: int = 15
    loop_detection_window: int = 3
    default_tool_timeout_s: float = 30.0
    orchestration_timeout_s: float = 300.0
    input_guard_enabled: bool = True
    intermediate_guard_enabled: bool = True
    output_guard_enabled: bool = True
    transactional_commit: bool = True
    fallback_escalation_enabled: bool = True
    max_token_budget: int = 4096
    temperature: float = 0.1
```
5. Create packages/workflow/__init__.py exporting WorkflowConfig and all exceptions in __all__.
6. Create stub files (e.g. empty classes or functions with pass) for future implementation:
   - packages/workflow/state_machine.py
   - packages/workflow/loop_detector.py
   - packages/workflow/tool_registry.py
   - packages/workflow/planner.py
   - packages/workflow/orchestrator.py
   - packages/workflow/tools/__init__.py
   - packages/workflow/tools/base.py
   - packages/workflow/tools/search_laws.py
   - packages/workflow/tools/search_judgments.py
   - packages/workflow/tools/ask_user.py
   - packages/workflow/tools/draft_notice.py
   - packages/workflow/tools/draft_rti.py
   - packages/workflow/tools/draft_complaint.py
   - packages/workflow/tools/verify_citation.py
   - packages/workflow/tools/terminate.py
7. Implement basic tests under packages/workflow/tests/:
   - test_errors.py (verifying hierarchy and raise behaviors)
   - test_config.py (verifying default values and initialization overrides)
   - test_boundary.py (AST boundary check to ensure no imports of packages.api or packages.ui)

Verification commands to run:
- Install the package in editable mode: `pip install -e packages/workflow`
- Run the tests: `python -m unittest discover -s packages/workflow/tests -p "test_*.py" -v`
Ensure all tests pass cleanly. Document your build/test commands and results in your handoff report.
