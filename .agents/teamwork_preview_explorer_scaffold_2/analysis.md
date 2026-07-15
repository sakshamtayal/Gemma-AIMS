# Milestone 1 Design: Scaffold and Configuration of `packages/workflow`

This report provides the detailed layout, configuration specs, exception hierarchy, and test designs for Milestone 1 of `packages/workflow`.

## 1. Package Directory Structure

To align with the project conventions (e.g., `packages/ai`, `packages/shieldai`, `packages/rag`), the `packages/workflow` package should have the following structure:

```
packages/workflow/
├── pyproject.toml
├── __init__.py
├── errors.py
├── config.py
├── orchestrator.py              # (Placeholder for Milestone 2-6)
├── planner.py                   # (Placeholder for Milestone 5)
├── state_machine.py             # (Placeholder for Milestone 2)
├── tool_registry.py             # (Placeholder for Milestone 3)
├── loop_detector.py             # (Placeholder for Milestone 2)
├── tools/
│   ├── __init__.py
│   ├── base.py                  # (Placeholder for Milestone 3)
│   ├── search_laws.py           # (Placeholder for Milestone 4)
│   ├── search_judgments.py      # (Placeholder for Milestone 4)
│   ├── ask_user.py              # (Placeholder for Milestone 4)
│   ├── draft_notice.py          # (Placeholder for Milestone 4)
│   ├── draft_rti.py             # (Placeholder for Milestone 4)
│   ├── draft_complaint.py       # (Placeholder for Milestone 4)
│   ├── verify_citation.py       # (Placeholder for Milestone 4)
│   └── terminate.py             # (Placeholder for Milestone 4)
└── tests/
    ├── __init__.py
    ├── test_errors.py
    ├── test_config.py
    ├── test_orchestrator.py      # (Placeholder for Milestone 6)
    ├── test_planner.py           # (Placeholder for Milestone 5)
    ├── test_state_machine.py     # (Placeholder for Milestone 2)
    ├── test_tool_registry.py     # (Placeholder for Milestone 3)
    ├── test_loop_detector.py     # (Placeholder for Milestone 2)
    ├── test_tools.py            # (Placeholder for Milestone 4)
    └── test_boundary.py         # (Placeholder for Milestone 6/7)
```

---

## 2. Package Configuration (`packages/workflow/config.py`)

Following the style of `packages/rag/config.py`, we implement a configuration class using a dataclass. This gathers all execution parameters, step counts, timeouts, and inference overrides.

### Implementation Specification (`packages/workflow/config.py`)

```python
"""Workflow configuration — all tuneable parameters in one place."""

from dataclasses import dataclass


@dataclass
class WorkflowConfig:
    """Configuration parameters for the Workflow orchestrator and planner.
    
    Attributes:
        max_steps: The maximum step count allowed in a ReAct loop.
            Default is 15 steps.
        default_tool_timeout_s: Default timeout in seconds for tool executions.
            Default is 30.0 seconds.
        planner_temperature: The temperature parameter passed to the AI inference
            engine during planning steps. Default is 0.1.
        planner_max_tokens: The maximum token budget allocated for planning
            responses. Default is 2048.
        planner_system_instruction: The target system instruction/persona template.
            Default is "react_planner_v1".
        shieldai_enabled: Whether to run ShieldAI input, intermediate, and output
            guards. Default is True.
        transaction_retry_limit: Maximum number of retries for transaction commits
            on serialization or transient database failures. Default is 3.
    """

    max_steps: int = 15
    default_tool_timeout_s: float = 30.0
    planner_temperature: float = 0.1
    planner_max_tokens: int = 2048
    planner_system_instruction: str = "react_planner_v1"
    shieldai_enabled: bool = True
    transaction_retry_limit: int = 3
```

---

## 3. Exception Hierarchy (`packages/workflow/errors.py`)

Aligning with the exception hierarchies of `packages/ai` and `packages/shieldai`, all custom workflow exceptions will inherit from a base `WorkflowException`.

### Implementation Specification (`packages/workflow/errors.py`)

```python
"""Workflow Exception Hierarchy for NyayaBot.

These exception classes establish a standard, unified hierarchy for all
workflow orchestration, state machine transitions, loop detection, and
tool execution errors.
"""


class WorkflowException(Exception):
    """Base exception for all packages/workflow errors."""


class WorkflowConfigurationError(WorkflowException):
    """Raised on missing configuration parameters or invalid configuration ranges."""


class StateTransitionError(WorkflowException):
    """Raised when a Case lifecycle state transition is invalid or forbidden by the state chart."""


class LoopDetectionError(WorkflowException):
    """Raised when the loop detector flags runaway or infinite tool repetition."""


class MaxStepsExceededError(WorkflowException):
    """Raised when the ReAct loop exceeds the maximum step limit."""


class PlannerError(WorkflowException):
    """Raised when the planner fails to construct a plan, project Case context, or parse model output."""


class OrchestrationError(WorkflowException):
    """Raised on general orchestrator step failures or transaction coordination violations."""


class ToolError(WorkflowException):
    """Base exception for all tool registry and tool execution errors."""


class ToolNotFoundError(ToolError):
    """Raised when a requested tool name is not registered in the tool registry."""


class ToolParameterValidationError(ToolError):
    """Raised when parameters passed to a tool do not validate against its schema."""


class ToolExecutionError(ToolError):
    """Raised when a tool execution fails or encounters a runtime error."""
```

---

## 4. Standalone Installation Configuration (`packages/workflow/pyproject.toml`)

To ensure the package can be installed standalone via `pip install -e packages/workflow`, we configure it to declare standard dependency ranges on its sibling packages and third-party libraries.

### Implementation Specification (`packages/workflow/pyproject.toml`)

```toml
[build-system]
requires = ["setuptools>=75"]
build-backend = "setuptools.build_meta"

[project]
name = "nyayabot-workflow"
version = "1.0.0"
description = "NyayaBot Workflow Orchestrator — ReAct loop state machine & transaction supervisor"
requires-python = ">=3.11"
dependencies = [
    "nyayabot-domain>=1.0.0,<2.0.0",
    "nyayabot-database>=1.0.0,<2.0.0",
    "nyayabot-ai>=1.0.0,<2.0.0",
    "nyayabot-rag>=1.0.0,<2.0.0",
    "nyayabot-shieldai>=1.0.0,<2.0.0",
    "pydantic>=2.0.0,<3.0.0",
]

[tool.setuptools]
packages = [
    "packages.workflow",
    "packages.workflow.tools",
    "packages.workflow.tests",
]

[tool.setuptools.package-dir]
"packages.workflow" = "."
```

---

## 5. Package Exports (`packages/workflow/__init__.py`)

This file exposes the configuration and exception hierarchy for other parts of the application. In later milestones, it will also expose the `WorkflowOrchestrator`, `WorkflowPlanner`, and `ToolRegistry`.

### Implementation Specification (`packages/workflow/__init__.py`)

```python
"""NyayaBot Workflow Orchestrator Public API."""

from packages.workflow.config import WorkflowConfig
from packages.workflow.errors import (
    WorkflowException,
    WorkflowConfigurationError,
    StateTransitionError,
    LoopDetectionError,
    MaxStepsExceededError,
    PlannerError,
    OrchestrationError,
    ToolError,
    ToolNotFoundError,
    ToolParameterValidationError,
    ToolExecutionError,
)

__all__ = [
    "WorkflowConfig",
    "WorkflowException",
    "WorkflowConfigurationError",
    "StateTransitionError",
    "LoopDetectionError",
    "MaxStepsExceededError",
    "PlannerError",
    "OrchestrationError",
    "ToolError",
    "ToolNotFoundError",
    "ToolParameterValidationError",
    "ToolExecutionError",
]
```

---

## 6. Basic Unit Tests

We design `test_config.py` and `test_errors.py` using standard `unittest` format to verify correct instantiation, defaults, and exception inheritance.

### Implementation Specification (`packages/workflow/tests/test_config.py`)

```python
"""Tests for Workflow configuration module."""

import unittest
from packages.workflow.config import WorkflowConfig


class TestWorkflowConfig(unittest.TestCase):
    """Unit tests for WorkflowConfig."""

    def test_default_values(self) -> None:
        """Verify default configuration values are correctly initialized."""
        config = WorkflowConfig()
        self.assertEqual(config.max_steps, 15)
        self.assertEqual(config.default_tool_timeout_s, 30.0)
        self.assertEqual(config.planner_temperature, 0.1)
        self.assertEqual(config.planner_max_tokens, 2048)
        self.assertEqual(config.planner_system_instruction, "react_planner_v1")
        self.assertTrue(config.shieldai_enabled)
        self.assertEqual(config.transaction_retry_limit, 3)

    def test_override_values(self) -> None:
        """Verify configuration values can be overridden during initialization."""
        config = WorkflowConfig(
            max_steps=10,
            default_tool_timeout_s=15.5,
            planner_temperature=0.5,
            planner_max_tokens=1024,
            planner_system_instruction="custom_planner",
            shieldai_enabled=False,
            transaction_retry_limit=5,
        )
        self.assertEqual(config.max_steps, 10)
        self.assertEqual(config.default_tool_timeout_s, 15.5)
        self.assertEqual(config.planner_temperature, 0.5)
        self.assertEqual(config.planner_max_tokens, 1024)
        self.assertEqual(config.planner_system_instruction, "custom_planner")
        self.assertFalse(config.shieldai_enabled)
        self.assertEqual(config.transaction_retry_limit, 5)


if __name__ == "__main__":
    unittest.main()
```

### Implementation Specification (`packages/workflow/tests/test_errors.py`)

```python
"""Tests for Workflow exception hierarchy."""

import unittest
from packages.workflow.errors import (
    WorkflowException,
    WorkflowConfigurationError,
    StateTransitionError,
    LoopDetectionError,
    MaxStepsExceededError,
    PlannerError,
    OrchestrationError,
    ToolError,
    ToolNotFoundError,
    ToolParameterValidationError,
    ToolExecutionError,
)


class TestWorkflowErrors(unittest.TestCase):
    """Unit tests verifying hierarchy and instantiation of workflow exceptions."""

    def test_exceptions_inherit_from_base(self) -> None:
        """Ensure all custom workflow exceptions inherit from WorkflowException."""
        self.assertTrue(issubclass(WorkflowException, Exception))
        self.assertTrue(issubclass(WorkflowConfigurationError, WorkflowException))
        self.assertTrue(issubclass(StateTransitionError, WorkflowException))
        self.assertTrue(issubclass(LoopDetectionError, WorkflowException))
        self.assertTrue(issubclass(MaxStepsExceededError, WorkflowException))
        self.assertTrue(issubclass(PlannerError, WorkflowException))
        self.assertTrue(issubclass(OrchestrationError, WorkflowException))
        
        # Tool errors sub-hierarchy
        self.assertTrue(issubclass(ToolError, WorkflowException))
        self.assertTrue(issubclass(ToolNotFoundError, ToolError))
        self.assertTrue(issubclass(ToolParameterValidationError, ToolError))
        self.assertTrue(issubclass(ToolExecutionError, ToolError))

    def test_exception_messages(self) -> None:
        """Verify exceptions can be raised with meaningful custom error messages."""
        with self.assertRaises(WorkflowConfigurationError) as ctx:
            raise WorkflowConfigurationError("Invalid value range")
        self.assertEqual(str(ctx.exception), "Invalid value range")

        with self.assertRaises(StateTransitionError) as ctx:
            raise StateTransitionError("Transition from Intake to Closed is not allowed")
        self.assertEqual(str(ctx.exception), "Transition from Intake to Closed is not allowed")

        with self.assertRaises(LoopDetectionError) as ctx:
            raise LoopDetectionError("Repeated action loop detected")
        self.assertEqual(str(ctx.exception), "Repeated action loop detected")

        with self.assertRaises(MaxStepsExceededError) as ctx:
            raise MaxStepsExceededError("ReAct loop exceeded limit of 15 steps")
        self.assertEqual(str(ctx.exception), "ReAct loop exceeded limit of 15 steps")

        with self.assertRaises(ToolNotFoundError) as ctx:
            raise ToolNotFoundError("Tool 'search_statutes' is not registered")
        self.assertEqual(str(ctx.exception), "Tool 'search_statutes' is not registered")


if __name__ == "__main__":
    unittest.main()
```
