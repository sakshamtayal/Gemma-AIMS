# Analysis: Milestone 2 — State Machine and Loop Detector

## 1. Executive Summary
This document designs the implementation of `WorkflowStateMachine` and `LoopDetector` for `packages/workflow`, adhering to the domain constraints defined in `packages/domain` and testing standards of the codebase. It details the discrepancy between draft specifications and actual domain code, and provides the complete, machine-applicable code designs for the source and test files.

---

## 2. Evidence Chain & Observations

### Observation 1: Allowed Case States
The exact Case states are defined in `packages/domain/lifecycle.py` via the `CaseState` string-valued Enum:
- Source path: `packages/domain/lifecycle.py` (lines 6-15)
- Verbatim definition:
  ```python
  class CaseState(str, Enum):
      OPEN = "Open"
      INTAKE = "Intake"
      RESEARCHING = "Researching"
      PLANNING = "Planning"
      DRAFTING = "Drafting"
      REVIEW = "Review"
      CLOSED = "Closed"
      ARCHIVED = "Archived"
      ESCALATED = "Escalated"
  ```
- Verification: `view_file` on `packages/domain/lifecycle.py` confirms this definition.

### Observation 2: Allowed Transitions
The allowed lifecycle transitions are defined in `packages/domain/lifecycle.py` via `CaseLifecycle.ALLOWED_TRANSITIONS`:
- Source path: `packages/domain/lifecycle.py` (lines 34-44)
- Verbatim mapping:
  ```python
  ALLOWED_TRANSITIONS: Dict[CaseState, Set[CaseState]] = {
      CaseState.OPEN: {CaseState.INTAKE, CaseState.ARCHIVED},
      CaseState.INTAKE: {CaseState.RESEARCHING, CaseState.ESCALATED},
      CaseState.RESEARCHING: {CaseState.PLANNING, CaseState.ESCALATED},
      CaseState.PLANNING: {CaseState.DRAFTING, CaseState.REVIEW, CaseState.ESCALATED},
      CaseState.DRAFTING: {CaseState.REVIEW},
      CaseState.REVIEW: {CaseState.CLOSED},
      CaseState.CLOSED: {CaseState.ARCHIVED},
      CaseState.ESCALATED: {CaseState.REVIEW},
      CaseState.ARCHIVED: set(),  # terminal state
  }
  ```
- Verification: `view_file` on `packages/domain/lifecycle.py` confirms this mapping.

### Observation 3: Exception Definitions
The exceptions for state machine transitions and loop detection are defined in `packages/workflow/errors.py`:
- `InvalidStateTransitionError` (subclass of `StateMachineError` -> `WorkflowException`)
- `RunawayLoopError` (subclass of `LoopDetectionError` -> `WorkflowException`)
- Verification: `view_file` on `packages/workflow/errors.py` (lines 16-18, 31-33) confirms their hierarchy and existence.

### Observation 4: Draft Specs vs. Domain Discrepancies
The transition table in `docs/WORKFLOW_IMPLEMENTATION_PLAN.md` (Section 8) lists intermediate transition states such as `Verify` and `ClarifyFacts` (which maps to Intake, or is another state?):
- Verbatim Table Excerpt:
  - `Planning` $\rightarrow$ `Drafting`, `Verify`, `Escalated`
  - `Drafting` $\rightarrow$ `Verify`, `Review`
  - `Verify` $\rightarrow$ `ClarifyFacts` (Intake), `Drafting`
- However, `Verify` and `ClarifyFacts` do not exist in the `CaseState` enum within the domain code, and `CaseLifecycle.validate_transition` is directly called inside `Case.transition_to` (in `packages/domain/entities.py`).
- Rationale: Since `Case` aggregate root strictly validates transitions using `CaseLifecycle.validate_transition`, attempting to transition to conceptual states like `Verify` or `ClarifyFacts` would raise `InvalidStateTransitionError` from the domain layer. Thus, `WorkflowStateMachine` must strictly align with the transitions defined in `CaseLifecycle`.

---

## 3. Workflow State Machine Design

The state machine will reside in `packages/workflow/state_machine.py`. It should:
1. Expose `can_transition(current, target) -> bool`.
2. Expose `transition(current, target) -> CaseState`.
3. Support both `CaseState` enums and their equivalent string values (e.g. `"Open"`, `"Intake"`) for compatibility with API payloads.
4. Propagate `packages.workflow.errors.InvalidStateTransitionError` when an illegal state change is triggered.

### Proposed Code for `packages/workflow/state_machine.py`
```python
from typing import Union
from packages.domain import CaseState, CaseLifecycle
from packages.domain.exceptions import InvalidStateTransitionError as DomainInvalidStateTransitionError
from packages.workflow.errors import InvalidStateTransitionError

class WorkflowStateMachine:
    """Evaluates and coordinates valid lifecycle transitions for Case objects."""

    @staticmethod
    def can_transition(current: Union[CaseState, str], target: Union[CaseState, str]) -> bool:
        """Evaluate if the transition is allowed by the CaseLifecycle transition rules.
        
        Accepts either CaseState enum members or their string representations.
        Returns True if the transition is allowed, False otherwise.
        """
        try:
            if isinstance(current, str):
                current = CaseState(current)
            if isinstance(target, str):
                target = CaseState(target)
        except ValueError:
            return False

        try:
            CaseLifecycle.validate_transition(current, target)
            return True
        except DomainInvalidStateTransitionError:
            return False

    @staticmethod
    def transition(current: Union[CaseState, str], target: Union[CaseState, str]) -> CaseState:
        """Transitions from the current state to the target state.
        
        Returns the target CaseState enum if valid.
        Raises packages.workflow.errors.InvalidStateTransitionError if invalid.
        """
        try:
            if isinstance(current, str):
                current_state = CaseState(current)
            else:
                current_state = current

            if isinstance(target, str):
                target_state = CaseState(target)
            else:
                target_state = target
        except ValueError as e:
            raise InvalidStateTransitionError(f"Invalid state specified: {e}") from e

        try:
            CaseLifecycle.validate_transition(current_state, target_state)
            return target_state
        except DomainInvalidStateTransitionError as e:
            raise InvalidStateTransitionError(
                f"Transition from {current_state.value} to {target_state.value} is not permitted."
            ) from e
```

---

## 4. Loop Detector Design

The loop detector will reside in `packages/workflow/loop_detector.py`. It should:
1. Accept a list of actions/steps.
2. Determine if the same action (identical tool name and parameters) has been executed consecutively $\ge 3$ times (or a configurable window size).
3. Be robust enough to inspect both objects (with attributes `tool_name`/`name` and `parameters`/`params`) and dictionaries (with matching keys).
4. Raise `RunawayLoopError` from `packages.workflow.errors`.

### Proposed Code for `packages/workflow/loop_detector.py`
```python
from typing import List, Any
from packages.workflow.errors import RunawayLoopError

class LoopDetector:
    """Loop detector to identify repetitive/runaway tool actions."""

    def __init__(self, window: int = 3):
        self.window = window

    def check_for_loops(self, actions: List[Any]) -> None:
        """Analyze a sequence of scheduled actions/steps.
        
        If the same action (same tool name and parameters) is repeated consecutively
        >= self.window times, raise RunawayLoopError.
        """
        if len(actions) < self.window:
            return

        # Scan the entire sequence for consecutive repetitions of size >= window
        consecutive_count = 1
        for i in range(1, len(actions)):
            if self._are_actions_identical(actions[i], actions[i - 1]):
                consecutive_count += 1
                if consecutive_count >= self.window:
                    name = self._get_tool_name(actions[i])
                    params = self._get_parameters(actions[i])
                    raise RunawayLoopError(
                        f"Runaway loop detected: the action '{name}' "
                        f"with parameters {params} was repeated consecutively "
                        f"{consecutive_count} times."
                    )
            else:
                consecutive_count = 1

    def _are_actions_identical(self, action1: Any, action2: Any) -> bool:
        name1 = self._get_tool_name(action1)
        name2 = self._get_tool_name(action2)
        params1 = self._get_parameters(action1)
        params2 = self._get_parameters(action2)
        return name1 == name2 and params1 == params2

    def _get_tool_name(self, action: Any) -> str:
        name = getattr(action, "tool_name", None) or getattr(action, "name", None)
        if name is None and isinstance(action, dict):
            name = action.get("tool_name") or action.get("name")
        return name or ""

    def _get_parameters(self, action: Any) -> dict:
        params = getattr(action, "parameters", None) or getattr(action, "params", None)
        if params is None and isinstance(action, dict):
            params = action.get("parameters") or action.get("params")
        return params if isinstance(params, dict) else {}
```

---

## 5. Unit Test Suite Design

The unit tests must reside in `packages/workflow/tests/` and use python's built-in `unittest` framework to align with existing test suites.

### Proposed Code for `packages/workflow/tests/test_state_machine.py`
```python
import unittest
from packages.domain import CaseState
from packages.workflow.state_machine import WorkflowStateMachine
from packages.workflow.errors import InvalidStateTransitionError

class TestWorkflowStateMachine(unittest.TestCase):
    def test_can_transition_valid(self):
        # Open -> Intake, Archived
        self.assertTrue(WorkflowStateMachine.can_transition(CaseState.OPEN, CaseState.INTAKE))
        self.assertTrue(WorkflowStateMachine.can_transition(CaseState.OPEN, CaseState.ARCHIVED))

        # Intake -> Researching, Escalated
        self.assertTrue(WorkflowStateMachine.can_transition(CaseState.INTAKE, CaseState.RESEARCHING))
        self.assertTrue(WorkflowStateMachine.can_transition(CaseState.INTAKE, CaseState.ESCALATED))

        # Researching -> Planning, Escalated
        self.assertTrue(WorkflowStateMachine.can_transition(CaseState.RESEARCHING, CaseState.PLANNING))
        self.assertTrue(WorkflowStateMachine.can_transition(CaseState.RESEARCHING, CaseState.ESCALATED))

        # Planning -> Drafting, Review, Escalated
        self.assertTrue(WorkflowStateMachine.can_transition(CaseState.PLANNING, CaseState.DRAFTING))
        self.assertTrue(WorkflowStateMachine.can_transition(CaseState.PLANNING, CaseState.REVIEW))
        self.assertTrue(WorkflowStateMachine.can_transition(CaseState.PLANNING, CaseState.ESCALATED))

        # Drafting -> Review
        self.assertTrue(WorkflowStateMachine.can_transition(CaseState.DRAFTING, CaseState.REVIEW))

        # Review -> Closed
        self.assertTrue(WorkflowStateMachine.can_transition(CaseState.REVIEW, CaseState.CLOSED))

        # Closed -> Archived
        self.assertTrue(WorkflowStateMachine.can_transition(CaseState.CLOSED, CaseState.ARCHIVED))

        # Escalated -> Review
        self.assertTrue(WorkflowStateMachine.can_transition(CaseState.ESCALATED, CaseState.REVIEW))

    def test_can_transition_invalid(self):
        # Open -> Planning, Closed
        self.assertFalse(WorkflowStateMachine.can_transition(CaseState.OPEN, CaseState.PLANNING))
        self.assertFalse(WorkflowStateMachine.can_transition(CaseState.OPEN, CaseState.CLOSED))

        # Archived (terminal) -> Open
        self.assertFalse(WorkflowStateMachine.can_transition(CaseState.ARCHIVED, CaseState.OPEN))

        # Drafting -> Intake
        self.assertFalse(WorkflowStateMachine.can_transition(CaseState.DRAFTING, CaseState.INTAKE))

    def test_can_transition_string_representation(self):
        self.assertTrue(WorkflowStateMachine.can_transition("Open", "Intake"))
        self.assertFalse(WorkflowStateMachine.can_transition("Open", "Closed"))
        self.assertFalse(WorkflowStateMachine.can_transition("Open", "InvalidState"))
        self.assertFalse(WorkflowStateMachine.can_transition("InvalidState", "Open"))

    def test_transition_valid(self):
        self.assertEqual(WorkflowStateMachine.transition(CaseState.OPEN, CaseState.INTAKE), CaseState.INTAKE)
        self.assertEqual(WorkflowStateMachine.transition("Open", "Intake"), CaseState.INTAKE)

    def test_transition_invalid_raises_error(self):
        with self.assertRaises(InvalidStateTransitionError):
            WorkflowStateMachine.transition(CaseState.OPEN, CaseState.CLOSED)

        with self.assertRaises(InvalidStateTransitionError):
            WorkflowStateMachine.transition("Open", "Closed")

        with self.assertRaises(InvalidStateTransitionError):
            WorkflowStateMachine.transition("Open", "InvalidState")
```

### Proposed Code for `packages/workflow/tests/test_loop_detector.py`
```python
import unittest
from packages.workflow.loop_detector import LoopDetector
from packages.workflow.errors import RunawayLoopError

class MockAction:
    def __init__(self, tool_name: str, parameters: dict):
        self.tool_name = tool_name
        self.parameters = parameters

class TestLoopDetector(unittest.TestCase):
    def setUp(self):
        self.detector = LoopDetector(window=3)

    def test_no_loop_under_limit(self):
        # 2 identical actions do not trigger when window = 3
        actions = [
            MockAction("search_laws", {"query": "RTI Act"}),
            MockAction("search_laws", {"query": "RTI Act"})
        ]
        self.detector.check_for_loops(actions)

    def test_consecutive_repetition_raises_error(self):
        # 3 identical consecutive actions trigger error
        actions = [
            MockAction("search_laws", {"query": "RTI Act"}),
            MockAction("search_laws", {"query": "RTI Act"}),
            MockAction("search_laws", {"query": "RTI Act"})
        ]
        with self.assertRaises(RunawayLoopError):
            self.detector.check_for_loops(actions)

    def test_non_consecutive_repetition_does_not_trigger(self):
        # Repeated but not consecutively
        actions = [
            MockAction("search_laws", {"query": "RTI Act"}),
            MockAction("ask_user", {"question": "What is your age?"}),
            MockAction("search_laws", {"query": "RTI Act"}),
            MockAction("ask_user", {"question": "What is your age?"}),
            MockAction("search_laws", {"query": "RTI Act"})
        ]
        self.detector.check_for_loops(actions)

    def test_same_tool_different_parameters_does_not_trigger(self):
        # Same tool name, different parameters
        actions = [
            MockAction("search_laws", {"query": "RTI Act Section 6"}),
            MockAction("search_laws", {"query": "RTI Act Section 7"}),
            MockAction("search_laws", {"query": "RTI Act Section 8"})
        ]
        self.detector.check_for_loops(actions)

    def test_loop_with_dict_actions(self):
        # Test loop detection works with dictionary actions
        actions = [
            {"tool_name": "search_laws", "parameters": {"query": "RTI"}},
            {"tool_name": "search_laws", "parameters": {"query": "RTI"}},
            {"tool_name": "search_laws", "parameters": {"query": "RTI"}}
        ]
        with self.assertRaises(RunawayLoopError):
            self.detector.check_for_loops(actions)

    def test_loop_anywhere_in_sequence(self):
        # Loop occurred in the middle of a longer sequence
        actions = [
            MockAction("ask_user", {"question": "Provide name"}),
            MockAction("search_laws", {"query": "RTI"}),
            MockAction("search_laws", {"query": "RTI"}),
            MockAction("search_laws", {"query": "RTI"}),
            MockAction("draft_notice", {"template": "rti_notice"})
        ]
        with self.assertRaises(RunawayLoopError):
            self.detector.check_for_loops(actions)

    def test_custom_window_size(self):
        custom_detector = LoopDetector(window=5)
        # 4 identical actions do not trigger
        actions = [MockAction("search_laws", {"query": "RTI"})] * 4
        custom_detector.check_for_loops(actions)

        # 5 identical actions do trigger
        actions.append(MockAction("search_laws", {"query": "RTI"}))
        with self.assertRaises(RunawayLoopError):
            custom_detector.check_for_loops(actions)
```
