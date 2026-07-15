# Milestone 1: Scaffold and Configuration Design for `packages/workflow`

This report provides the technical design, API specifications, and directory structure for Milestone 1 of the new workflow orchestration package `packages/workflow` (internally packaged as `nyayabot-workflow`).

---

## 1. Directory Structure

To align with existing sibling packages (like `packages/ai`, `packages/shieldai`, `packages/rag`), the `packages/workflow` directory will follow the structure shown below. 

```
packages/workflow/
├── __init__.py                  # Exposes Public APIs
├── errors.py                    # Custom Workflow Exception Hierarchy
├── config.py                    # Configuration parameters (WorkflowConfig)
├── orchestrator.py              # Main ReAct loop orchestrator (Milestone 6)
├── planner.py                   # Translates Case state to AIRequest (Milestone 5)
├── state_machine.py             # Case state machine transition rules (Milestone 2)
├── tool_registry.py             # Tool registration and parameter validation (Milestone 3)
├── loop_detector.py             # Runaway/infinite loop prevention (Milestone 2)
├── pyproject.toml               # Standalone pyproject configuration (Milestone 1)
├── tools/                       # Subdirectory containing execution tools (Milestone 4)
│   ├── __init__.py              # Subpackage exports
│   ├── base.py                  # Tool protocol / base class
│   ├── search_laws.py           # Statutory search tool
│   ├── search_judgments.py      # Court case search tool
│   ├── ask_user.py              # Requests user clarification tool
│   ├── draft_notice.py          # Assembles draft legal notices
│   ├── draft_rti.py             # Right to Information template assembler
│   ├── draft_complaint.py       # Complaint drafting helper
│   ├── verify_citation.py       # ShieldAI citation checker
│   └── terminate.py             # Stops loop and transitions state
└── tests/                       # Unit and boundary tests (Milestones 1-7)
    ├── __init__.py
    ├── test_errors.py           # Unit tests for workflow errors (Milestone 1)
    ├── test_config.py           # Unit tests for configuration (Milestone 1)
    ├── test_state_machine.py    # Unit tests for state machine (Milestone 2)
    ├── test_loop_detector.py    # Unit tests for loop detector (Milestone 2)
    ├── test_tool_registry.py    # Unit tests for tool registry (Milestone 3)
    ├── test_tools.py            # Unit tests for concrete tools (Milestone 4)
    ├── test_planner.py          # Unit tests for planner logic (Milestone 5)
    ├── test_orchestrator.py     # Integration/unit tests for orchestrator (Milestone 6)
    └── test_boundary.py         # AST package boundary check (Milestone 1)
```

---

## 2. Standalone `pyproject.toml` Design

Based on sibling package files (specifically `/packages/ai/pyproject.toml` and `/packages/shieldai/pyproject.toml`), the workflow package setup must use `setuptools` build-backend, name the package `nyayabot-workflow`, and declare its dependencies on the local package versions to ensure standalone pip installations work.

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

### Validated Import & Dependency Alignment:
- **`nyayabot-domain`**: Matches the domain package dependency structure.
- **`nyayabot-database`**: Standard dependency for persistence operations on `CaseRepository`.
- **`nyayabot-ai`**: Required for `InferenceEngine` and templates.
- **`nyayabot-rag`**: Needed for tools querying statutory and judgment corpuses.
- **`nyayabot-shieldai`**: Necessary for input/intermediate/output guardrails.
- Sibling packages (`ai`, `rag`, `shieldai`) never import `packages/workflow`.
- Workflow never imports upstream packages (`api`, `ui`).

---

## 3. Exception Hierarchy in `packages/workflow/errors.py`

All exception classes are defined to inherit from a base `WorkflowException`. The hierarchy divides exceptions into four clear categories: State, Loop, Tool, and Planning errors.

```python
"""Workflow Orchestration Exception Hierarchy for NyayaBot.

All exceptions in the packages/workflow module inherit from the base class
WorkflowException. Subclasses address errors in state transitions, tool execution,
loop detection, and planning constraints.
"""


class WorkflowException(Exception):
    """Base exception for all errors in packages/workflow."""


class ConfigurationError(WorkflowException):
    """Raised when the workflow configuration is invalid or missing required params."""


class StateMachineError(WorkflowException):
    """Base exception for all state machine related errors."""


class InvalidStateTransitionError(StateMachineError):
    """Raised when an unauthorized or invalid Case state transition is attempted."""


class StateRecoveryError(StateMachineError):
    """Raised when the orchestrator fails to reconstruct or recover Case state."""


class LoopDetectionError(WorkflowException):
    """Base exception for ReAct loop execution anomalies."""


class RunawayLoopError(LoopDetectionError):
    """Raised when consecutive repeated identical actions indicate an infinite loop."""


class MaxStepsExceededError(LoopDetectionError):
    """Raised when the ReAct loop exceeds the maximum allowed step budget."""


class ToolExecutionError(WorkflowException):
    """Base exception for all errors during tool registration, validation, or run."""


class ToolNotFoundError(ToolExecutionError):
    """Raised when a requested tool name is not registered in the ToolRegistry."""


class ToolParameterError(ToolExecutionError):
    """Raised when tool arguments fail parameter validation or schema check."""


class ToolTimeoutError(ToolExecutionError):
    """Raised when a tool execution exceeds its configured timeout budget."""


class ToolRegistrationError(WorkflowException):
    """Raised when registering a tool fails (e.g. duplicate name or invalid protocol)."""


class PlanningError(WorkflowException):
    """Base exception for planning and LLM interaction errors."""


class ProposalParsingError(PlanningError):
    """Raised when the planner fails to parse the model output into structured actions."""
```

---

## 4. Configuration Options in `packages/workflow/config.py`

Following the `@dataclass` configuration pattern established in `/packages/rag/config.py`, the `packages/workflow/config.py` file groups execution limits, guardrail toggles, and loop constraints in a clean structure.

```python
"""Workflow configuration — tuneable execution parameters for the ReAct loop."""

from dataclasses import dataclass, field
from typing import List


@dataclass
class WorkflowConfig:
    """Configuration class for the Workflow orchestrator execution.

    Defines step boundaries, timeouts, and toggles for guardrails and logging.
    """

    # Execution step limits
    max_steps: int = 15
    """Maximum number of steps the ReAct loop can run before raising MaxStepsExceededError."""

    # Loop detection parameters
    loop_detection_window: int = 3
    """Number of consecutive identical actions required to trigger RunawayLoopError."""

    # Timeout rules (in seconds)
    default_tool_timeout_s: float = 30.0
    """Default execution time limit for any tool that doesn't define its own limit."""

    orchestration_timeout_s: float = 300.0
    """Overall execution limit for a single run of the ReAct orchestrator loop."""

    # Guardrail switches
    input_guard_enabled: bool = True
    """Toggle for running packages/shieldai InputGuard before model planning."""

    intermediate_guard_enabled: bool = True
    """Toggle for running packages/shieldai IntermediateGuard on tool results."""

    output_guard_enabled: bool = True
    """Toggle for running packages/shieldai OutputGuard on final response draft."""

    # Database & transactions
    transactional_commit: bool = True
    """Toggle for running state modifications and audits within an atomic database transaction."""

    # Model fallbacks
    fallback_escalation_enabled: bool = True
    """If True, escalates the case state to ESCALATED upon Model Rate Limit or complete backend failures."""
```

---

## 5. Basic Unit Tests to Implement

Three basic test suites will be included in the first milestone.

### `packages/workflow/tests/test_errors.py`
```python
"""Unit tests for Workflow exception definitions."""

import unittest
from packages.workflow.errors import (
    WorkflowException,
    ConfigurationError,
    StateMachineError,
    InvalidStateTransitionError,
    StateRecoveryError,
    LoopDetectionError,
    RunawayLoopError,
    MaxStepsExceededError,
    ToolExecutionError,
    ToolNotFoundError,
    ToolParameterError,
    ToolTimeoutError,
    ToolRegistrationError,
    PlanningError,
    ProposalParsingError,
)


class TestWorkflowErrors(unittest.TestCase):
    def test_exceptions_inherit_base(self):
        """Verify that all custom workflow exceptions inherit from WorkflowException."""
        self.assertTrue(issubclass(ConfigurationError, WorkflowException))
        self.assertTrue(issubclass(StateMachineError, WorkflowException))
        self.assertTrue(issubclass(InvalidStateTransitionError, StateMachineError))
        self.assertTrue(issubclass(StateRecoveryError, StateMachineError))
        
        self.assertTrue(issubclass(LoopDetectionError, WorkflowException))
        self.assertTrue(issubclass(RunawayLoopError, LoopDetectionError))
        self.assertTrue(issubclass(MaxStepsExceededError, LoopDetectionError))
        
        self.assertTrue(issubclass(ToolExecutionError, WorkflowException))
        self.assertTrue(issubclass(ToolNotFoundError, ToolExecutionError))
        self.assertTrue(issubclass(ToolParameterError, ToolExecutionError))
        self.assertTrue(issubclass(ToolTimeoutError, ToolExecutionError))
        self.assertTrue(issubclass(ToolRegistrationError, WorkflowException))
        
        self.assertTrue(issubclass(PlanningError, WorkflowException))
        self.assertTrue(issubclass(ProposalParsingError, PlanningError))

    def test_exception_string_message(self):
        """Verify exception message propagation."""
        exc = InvalidStateTransitionError("Forbidden transition from Open to Closed")
        self.assertEqual(str(exc), "Forbidden transition from Open to Closed")


if __name__ == "__main__":
    unittest.main()
```

### `packages/workflow/tests/test_config.py`
```python
"""Unit tests for WorkflowConfig default parameters and overrides."""

import unittest
from packages.workflow.config import WorkflowConfig


class TestWorkflowConfig(unittest.TestCase):
    def test_default_values(self):
        """Verify that the default settings conform to the architecture plan."""
        config = WorkflowConfig()
        self.assertEqual(config.max_steps, 15)
        self.assertEqual(config.loop_detection_window, 3)
        self.assertEqual(config.default_tool_timeout_s, 30.0)
        self.assertEqual(config.orchestration_timeout_s, 300.0)
        self.assertTrue(config.input_guard_enabled)
        self.assertTrue(config.intermediate_guard_enabled)
        self.assertTrue(config.output_guard_enabled)
        self.assertTrue(config.transactional_commit)
        self.assertTrue(config.fallback_escalation_enabled)

    def test_configuration_overrides(self):
        """Verify that config can be overridden during initialization."""
        config = WorkflowConfig(
            max_steps=10,
            input_guard_enabled=False,
            default_tool_timeout_s=5.0
        )
        self.assertEqual(config.max_steps, 10)
        self.assertFalse(config.input_guard_enabled)
        self.assertEqual(config.default_tool_timeout_s, 5.0)
        # Keep other defaults
        self.assertTrue(config.output_guard_enabled)


if __name__ == "__main__":
    unittest.main()
```

### `packages/workflow/tests/test_boundary.py`
```python
"""AST-based package boundary enforcement for packages/workflow.

Verifies at the AST level that workflow never imports from:
  - packages.api
  - packages.ui
"""

import ast
import unittest
from pathlib import Path

WORKFLOW_ROOT = Path(__file__).resolve().parents[1]

FORBIDDEN_PREFIXES = (
    "packages.api",
    "packages.ui",
)


class TestWorkflowBoundaries(unittest.TestCase):
    def test_no_forbidden_imports(self):
        """Verify workflow has no imports from api or ui."""
        violations = []
        for path in WORKFLOW_ROOT.rglob("*.py"):
            if "tests" in str(path):
                continue
            if path.name == "__init__.py" and path.parent != WORKFLOW_ROOT:
                continue
            self._check_file(path, violations)
        self.assertEqual(
            [], violations,
            "Workflow boundary violated:\n" + "\n".join(violations),
        )

    def _check_file(self, path: Path, violations: list):
        try:
            source = path.read_text(encoding="utf-8")
        except Exception:
            return
        try:
            tree = ast.parse(source, filename=str(path))
        except SyntaxError:
            return

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    for forbidden in FORBIDDEN_PREFIXES:
                        if alias.name == forbidden or alias.name.startswith(forbidden + "."):
                            violations.append(
                                f"{path.relative_to(WORKFLOW_ROOT.parent)}: "
                                f"import {alias.name}"
                            )
            elif isinstance(node, ast.ImportFrom):
                if node.module is None:
                    continue
                for forbidden in FORBIDDEN_PREFIXES:
                    if node.module == forbidden or node.module.startswith(forbidden + "."):
                        violations.append(
                            f"{path.relative_to(WORKFLOW_ROOT.parent)}: "
                            f"from {node.module} import {node.names[0].name}"
                        )


if __name__ == "__main__":
    unittest.main()
```
