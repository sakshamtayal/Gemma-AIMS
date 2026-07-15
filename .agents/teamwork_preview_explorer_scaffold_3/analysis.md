# Milestone 1: Scaffold and Configuration Analysis & Design Report

This report outlines the layout, packaging, and configuration specifications for `packages/workflow`, NyayaBot's Bounded ReAct state machine loop orchestrator. Sibling packages (`ai`, `database`, `domain`, `rag`, and `shieldai`) have been analyzed to align design decisions, packaging dependencies, coding styles, docstring formats, and verification bounds.

---

## 1. Sibling Package Alignment
Analysis of the existing codebase directories (`packages/ai`, `packages/database`, `packages/domain`, `packages/shieldai`, `packages/rag`) reveals the following architectural patterns and packaging standards:

1. **Build System & Packaging**: All packages use a standalone `pyproject.toml` employing `setuptools>=75` and mapping the module namespaces via:
   ```toml
   [tool.setuptools]
   packages = ["packages.<name>"]
   [tool.setuptools.package-dir]
   "packages.<name>" = "."
   ```
2. **Metadata & Dependencies**: Each package utilizes explicit version constraints (e.g., `nyayabot-domain>=1.0.0,<2.0.0`) and declares all dependency requirements under the `[project]` tag.
3. **Exceptions Structure**: Exception hierarchies are defined in a file dedicated to exceptions (either `errors.py` or `exceptions.py`). The base exceptions inherit from `Exception` and subclasses represent specific validation or engine failures rather than domain errors. We adopt `errors.py` as specified in `PROJECT.md`.
4. **Configuration Design**: Configurations are declared via Python standard library `@dataclass` wrapper classes (e.g., `RagConfig` in `packages/rag/config.py`). Tunable parameters are explicitly typed, set to defensive defaults, and support instantiation-time overrides.
5. **Testing Conventions**: Unit tests utilize python's built-in `unittest` library. Sibling packages feature a boundary verification test using the `ast` module (e.g., `TestAIPackageBoundaries` in `test_interfaces.py`) to statically enforce layer separation.

---

## 2. Proposed Package Directory Structure

Consistent with `WORKFLOW_IMPLEMENTATION_PLAN.md` and sibling directory conventions, the proposed structure is:

```
packages/workflow/
├── pyproject.toml               # Standalone packaging definition
├── __init__.py                  # Public exports (Orchestrator, Planner, ToolRegistry, etc.)
├── errors.py                    # WorkflowException hierarchy
├── config.py                    # WorkflowConfig (execution parameters)
├── orchestrator.py              # Main ReAct loop controller (Milestone 6)
├── planner.py                   # Context projection & action planning (Milestone 5)
├── state_machine.py             # Valid lifecycle state transitions (Milestone 2)
├── tool_registry.py             # Registry and validation of tools (Milestone 3)
├── loop_detector.py             # Runaway/infinite loop detection (Milestone 2)
├── tools/                       # Folder containing concrete tool definitions (Milestone 4)
│   ├── __init__.py              # Tool module exports
│   ├── base.py                  # Base class/protocol for tools
│   ├── search_laws.py           # Statutory retriever wrapper
│   ├── search_judgments.py      # Court judgment retriever wrapper
│   ├── ask_user.py              # Human clarification tool
│   ├── draft_notice.py          # Legal notice generator
│   ├── draft_rti.py             # Right to Information generator
│   ├── draft_complaint.py       # Draft complaint generator
│   ├── verify_citation.py       # ShieldAI verification wrapper
│   └── terminate.py             # ReAct loop termination tool
└── tests/                       # Unit and integration test suite
    ├── __init__.py
    ├── test_errors.py           # Exception hierarchy verification
    ├── test_config.py           # WorkflowConfig default checks
    ├── test_orchestrator.py     # Orchestrator unit tests
    ├── test_planner.py          # Planner unit tests
    ├── test_state_machine.py    # StateMachine transition rules
    ├── test_tool_registry.py    # Discovery and parameter validation tests
    ├── test_loop_detector.py    # Loop detection checks
    ├── test_tools.py            # Verification of all 8 tools
    └── test_boundary.py         # AST package boundaries verification
```

---

## 3. Configuration Options Specification (`packages/workflow/config.py`)

Tunable parameters are grouped into `WorkflowConfig` using `@dataclass` to govern ReAct execution boundaries, guardrails, fallback limits, and context sizes.

### Code Specification
```python
"""Workflow configuration — all tunable parameters in one place."""

from dataclasses import dataclass


@dataclass
class WorkflowConfig:
    """Configuration class for Workflow orchestration parameters."""

    # ReAct execution limits
    max_steps: int = 15
    """Maximum number of steps the ReAct loop executes before raising MaxStepsExceededError."""

    step_timeout_s: float = 30.0
    """Maximum timeout in seconds for executing a single step in the ReAct loop."""

    tool_timeout_s: float = 10.0
    """Default execution timeout in seconds for registered tools."""

    # Guardrail and safety switches
    enable_shieldai_guardrails: bool = True
    """Enable InputGuard, IntermediateGuard, and OutputGuard validation pipelines."""

    enable_loop_detection: bool = True
    """Enable loop protection to identify repeated/runaway action patterns."""

    loop_detection_window: int = 3
    """Number of repeated identical tool calls required to trigger loop detection."""

    # Transaction bounds
    enable_transaction_rollback: bool = True
    """Whether to roll back database commits upon step execution failures."""

    # Fallbacks and retry coordination
    primary_model_fallback_limit: int = 3
    """Maximum connection retry attempts before switching to the secondary/fallback adapter."""

    cooldown_period_s: float = 1.0
    """Cooldown time in seconds between retry attempts."""

    # Token allocations and prompt options
    max_token_budget: int = 4096
    """Upper limit of tokens allocated for context projection to prevent engine overflow."""

    temperature: float = 0.1
    """Inference temperature parameter for deterministic action proposals."""
```

---

## 4. Exception Hierarchy Specification (`packages/workflow/errors.py`)

All workflow-specific exceptions inherit from `WorkflowException` to maintain a distinct separation from persistence, domain, and AI-layer exception systems.

```
WorkflowException
├── WorkflowConfigurationError
├── StateTransitionError
├── LoopDetectionError
├── ToolError
│   ├── ToolRegistrationError
│   └── ToolExecutionError
├── PlannerError
│   ├── PromptFormattingError
│   └── ActionParsingError
└── ExecutionLimitError
    ├── MaxStepsExceededError
    └── TimeoutError
```

### Code Specification
```python
"""Workflow Exception Hierarchy for NyayaBot.

All exceptions in packages/workflow inherit from WorkflowException.
"""


class WorkflowException(Exception):
    """Base exception for all packages/workflow errors."""
    pass


class WorkflowConfigurationError(WorkflowException):
    """Raised when WorkflowConfig parameters are missing, invalid, or mismatched."""
    pass


class StateTransitionError(WorkflowException):
    """Raised when a Case lifecycle state transition violates domain validation rules."""
    pass


class LoopDetectionError(WorkflowException):
    """Raised by the LoopDetector when a runaway infinite loop of tool actions is detected."""
    pass


class ToolError(WorkflowException):
    """Base exception for tool-related failures."""
    pass


class ToolRegistrationError(ToolError):
    """Raised when registering a tool with duplicate names or invalid protocols."""
    pass


class ToolExecutionError(ToolError):
    """Raised when a tool fails to execute or its parameters fail schema validation."""
    pass


class PlannerError(WorkflowException):
    """Base exception for planning and prompt builder failures."""
    pass


class PromptFormattingError(PlannerError):
    """Raised when a template format mismatch occurs during AIRequest prompt generation."""
    pass


class ActionParsingError(PlannerError):
    """Raised when AI response fails structural GBNF parsing or action schema verification."""
    pass


class ExecutionLimitError(WorkflowException):
    """Base exception for execution limit boundaries."""
    pass


class MaxStepsExceededError(ExecutionLimitError):
    """Raised when the ReAct loop exceeds the maximum step count budget (default 15 steps)."""
    pass


class TimeoutError(ExecutionLimitError):
    """Raised when the orchestrator step or a tool execution exceeds its maximum allowed time boundary."""
    pass
```

---

## 5. Standalone Packaging Configuration (`packages/workflow/pyproject.toml`)

This configuration satisfies the requirement for a standalone installable package and properly imports local NyayaBot dependency modules using standard setuptools mapping.

### Code Specification
```toml
[build-system]
requires = ["setuptools>=75"]
build-backend = "setuptools.build_meta"

[project]
name = "nyayabot-workflow"
version = "1.0.0"
description = "NyayaBot Workflow Orchestrator — Bounded ReAct loop state machine coordination brain"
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
packages = ["packages.workflow"]

[tool.setuptools.package-dir]
"packages.workflow" = "."
```

---

## 6. Public API Interface (`packages/workflow/__init__.py`)

This handles exports for configurations and errors in Milestone 1, with placeholders for subsequent milestones.

### Code Specification
```python
"""NyayaBot Workflow Orchestrator — Bounded ReAct loop state machine coordination brain."""

from packages.workflow.config import WorkflowConfig
from packages.workflow.errors import (
    WorkflowException,
    WorkflowConfigurationError,
    StateTransitionError,
    LoopDetectionError,
    ToolError,
    ToolRegistrationError,
    ToolExecutionError,
    PlannerError,
    PromptFormattingError,
    ActionParsingError,
    ExecutionLimitError,
    MaxStepsExceededError,
    TimeoutError,
)

# Note: Sibling interfaces below will be imported here as they are developed:
# from packages.workflow.state_machine import WorkflowStateMachine, SessionState
# from packages.workflow.tool_registry import ToolRegistry, Tool, ToolResult
# from packages.workflow.planner import WorkflowPlanner, AgentAction
# from packages.workflow.orchestrator import WorkflowOrchestrator

__all__ = [
    # Configuration
    "WorkflowConfig",
    # Exceptions
    "WorkflowException",
    "WorkflowConfigurationError",
    "StateTransitionError",
    "LoopDetectionError",
    "ToolError",
    "ToolRegistrationError",
    "ToolExecutionError",
    "PlannerError",
    "PromptFormattingError",
    "ActionParsingError",
    "ExecutionLimitError",
    "MaxStepsExceededError",
    "TimeoutError",
]
```

---

## 7. Basic Unit and Boundary Tests Specifications

These three test specifications will be placed inside `packages/workflow/tests/` to verify the scaffold correctness.

### Test 1: Exception Hierarchy Verification (`packages/workflow/tests/test_errors.py`)
This test verifies inheritance, checking that subclassing logic remains intact, and ensuring the exceptions are raise-compliant.
```python
"""Unit tests verifying the Workflow Exception hierarchy and behaviors."""

import unittest
from packages.workflow.errors import (
    WorkflowException,
    WorkflowConfigurationError,
    StateTransitionError,
    LoopDetectionError,
    ToolError,
    ToolRegistrationError,
    ToolExecutionError,
    PlannerError,
    PromptFormattingError,
    ActionParsingError,
    ExecutionLimitError,
    MaxStepsExceededError,
    TimeoutError,
)


class TestWorkflowExceptions(unittest.TestCase):
    """Verifies that all defined exceptions are correctly structured and sub-classed."""

    def test_exception_inheritance(self):
        """Verify that all custom exceptions inherit from WorkflowException."""
        self.assertTrue(issubclass(WorkflowException, Exception))
        self.assertTrue(issubclass(WorkflowConfigurationError, WorkflowException))
        self.assertTrue(issubclass(StateTransitionError, WorkflowException))
        self.assertTrue(issubclass(LoopDetectionError, WorkflowException))
        
        # Tool Exception Branch
        self.assertTrue(issubclass(ToolError, WorkflowException))
        self.assertTrue(issubclass(ToolRegistrationError, ToolError))
        self.assertTrue(issubclass(ToolExecutionError, ToolError))
        
        # Planner Exception Branch
        self.assertTrue(issubclass(PlannerError, WorkflowException))
        self.assertTrue(issubclass(PromptFormattingError, PlannerError))
        self.assertTrue(issubclass(ActionParsingError, PlannerError))
        
        # Execution Limits Branch
        self.assertTrue(issubclass(ExecutionLimitError, WorkflowException))
        self.assertTrue(issubclass(MaxStepsExceededError, ExecutionLimitError))
        self.assertTrue(issubclass(TimeoutError, ExecutionLimitError))

    def test_raising_exceptions(self):
        """Verify that exceptions can be raised with messages and caught correctly."""
        with self.assertRaises(WorkflowException):
            raise WorkflowConfigurationError("Invalid configuration parameter.")

        with self.assertRaises(StateTransitionError):
            raise StateTransitionError("Transition not permitted.")

        with self.assertRaises(ToolError):
            raise ToolExecutionError("Tool 'search_laws' timed out.")

        with self.assertRaises(PlannerError):
            raise ActionParsingError("Failed to parse JSON schema.")

        with self.assertRaises(ExecutionLimitError):
            raise MaxStepsExceededError("ReAct loop exceeded 15 steps.")


if __name__ == "__main__":
    unittest.main()
```

### Test 2: Dataclass & Override Verification (`packages/workflow/tests/test_config.py`)
This test checks defaults, overridden parameter inputs, and types.
```python
"""Unit tests verifying the WorkflowConfig default values and configuration behavior."""

import unittest
from packages.workflow.config import WorkflowConfig


class TestWorkflowConfig(unittest.TestCase):
    """Verifies dataclass initializations, default options, and manual overrides."""

    def test_default_values(self):
        """Verify the architect's specified default values are correctly configured."""
        config = WorkflowConfig()
        
        # Execution limits
        self.assertEqual(config.max_steps, 15)
        self.assertEqual(config.step_timeout_s, 30.0)
        self.assertEqual(config.tool_timeout_s, 10.0)
        
        # Guardrails and loops
        self.assertTrue(config.enable_shieldai_guardrails)
        self.assertTrue(config.enable_loop_detection)
        self.assertEqual(config.loop_detection_window, 3)
        
        # Transaction rules
        self.assertTrue(config.enable_transaction_rollback)
        
        # Fallbacks
        self.assertEqual(config.primary_model_fallback_limit, 3)
        self.assertEqual(config.cooldown_period_s, 1.0)
        
        # Token budgets and models
        self.assertEqual(config.max_token_budget, 4096)
        self.assertEqual(config.temperature, 0.1)

    def test_overrides(self):
        """Verify that parameters can be overridden at instantiation time."""
        config = WorkflowConfig(
            max_steps=10,
            step_timeout_s=60.0,
            enable_shieldai_guardrails=False,
            max_token_budget=8192
        )
        self.assertEqual(config.max_steps, 10)
        self.assertEqual(config.step_timeout_s, 60.0)
        self.assertFalse(config.enable_shieldai_guardrails)
        self.assertEqual(config.max_token_budget, 8192)
        
        # Unspecified attributes must retain default values
        self.assertTrue(config.enable_loop_detection)
        self.assertEqual(config.temperature, 0.1)

    def test_immutable_type_defaults(self):
        """Verify that parameters are of expected types."""
        config = WorkflowConfig()
        self.assertIsInstance(config.max_steps, int)
        self.assertIsInstance(config.step_timeout_s, float)
        self.assertIsInstance(config.enable_shieldai_guardrails, bool)


if __name__ == "__main__":
    unittest.main()
```

### Test 3: AST Boundary Enforcement (`packages/workflow/tests/test_boundary.py`)
This test parses all `.py` files inside the package (excluding test scripts) and checks that no imports reference forbidden upstream layers (e.g. `packages/api` or `packages/ui`).
```python
"""Boundary verification tests using Abstract Syntax Trees (AST).

Asserts that packages/workflow does not import from packages/api or packages/ui,
ensuring strict compliance with the project dependency rules.
"""

import ast
import unittest
from pathlib import Path


class TestWorkflowPackageBoundaries(unittest.TestCase):
    """Verifies that packages/workflow conforms to structural imports limits."""

    def test_workflow_package_dependencies(self):
        """Enforces that packages/workflow depends only on allowed layers."""
        workflow_root = Path(__file__).resolve().parents[1]
        
        # Define allowed standard modules
        stdlib_modules = {
            "abc", "ast", "asyncio", "base64", "collections", "contextlib",
            "copy", "dataclasses", "datetime", "enum", "functools", "hashlib",
            "inspect", "io", "itertools", "json", "logging", "os", "pathlib", "re",
            "sqlite3", "struct", "subprocess", "sys", "tempfile", "threading", "time",
            "tomllib", "types", "typing", "typing_extensions", "unittest", "uuid", "warnings", "zoneinfo",
        }
        
        # Sibling packages that packages/workflow is allowed to import from
        allowed_packages = {
            "packages.domain",
            "packages.database",
            "packages.ai",
            "packages.rag",
            "packages.shieldai",
            "packages.workflow",
            "pydantic",
            "tenacity",
            "jinja2",
        }

        violations = []
        for path in workflow_root.glob("**/*.py"):
            # Skip virtual environments or cache directories
            if "tests" in path.parts or "__pycache__" in path.parts:
                continue

            source = path.read_text(encoding="utf-8")
            try:
                tree = ast.parse(source, filename=str(path))
            except SyntaxError as e:
                violations.append(f"{path.name} (SyntaxError): {e}")
                continue

            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        root = alias.name.split(".")[0]
                        # Check if base root is in stdlib or allowed packages
                        is_allowed = False
                        if root in stdlib_modules:
                            is_allowed = True
                        else:
                            for allowed in allowed_packages:
                                if alias.name.startswith(allowed):
                                    is_allowed = True
                                    break
                        if not is_allowed:
                            violations.append(f"{path.relative_to(workflow_root)}: import {alias.name}")
                elif isinstance(node, ast.ImportFrom):
                    if node.module is None:
                        continue
                    root = node.module.split(".")[0]
                    is_allowed = False
                    if root in stdlib_modules:
                        is_allowed = True
                    else:
                        for allowed in allowed_packages:
                            if node.module.startswith(allowed):
                                is_allowed = True
                                break
                    if not is_allowed:
                        violations.append(f"{path.relative_to(workflow_root)}: from {node.module} import ...")

        self.assertEqual(
            [], violations,
            "Workflow package boundary violated by unauthorized imports:\n" + "\n".join(violations)
        )


if __name__ == "__main__":
    unittest.main()
```
