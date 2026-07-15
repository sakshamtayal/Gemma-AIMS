# Milestone 2: State Machine and Loop Detector Design Analysis

## Summary of Core Findings
Milestone 2 requires implementing `WorkflowStateMachine` and `LoopDetector` within `packages/workflow`. Through analysis of `packages/domain/lifecycle.py`, the state machine maps directly to `CaseState` and `CaseLifecycle` transitions, highlighting and reconciling conceptual discrepancies (e.g. `Verify`/`ClarifyFacts`) between documentation and domain layer specifications. The `LoopDetector` is designed to monitor sequence repetition of consecutive identical actions (tool name and parameters) to prevent infinite loops by raising `RunawayLoopError`.

---

## 1. WorkflowStateMachine Design

### Domain Alignment and Mapping
In the domain model (`packages/domain/lifecycle.py`), Case states are defined using the `CaseState(str, Enum)` class. We map these to `SessionState` for workflow orchestration:

| Domain state (`CaseState`) | Workflow state (`SessionState`) | Notes / Value |
|---|---|---|
| `CaseState.OPEN` | `SessionState.OPEN` | `"Open"` |
| `CaseState.INTAKE` | `SessionState.INTAKE` | `"Intake"` (Maps to conceptual `"ClarifyFacts"`) |
| `CaseState.RESEARCHING` | `SessionState.RESEARCHING` | `"Researching"` |
| `CaseState.PLANNING` | `SessionState.PLANNING` | `"Planning"` |
| `CaseState.DRAFTING` | `SessionState.DRAFTING` | `"Drafting"` |
| `CaseState.REVIEW` | `SessionState.REVIEW` | `"Review"` |
| `CaseState.CLOSED` | `SessionState.CLOSED` | `"Closed"` |
| `CaseState.ARCHIVED` | `SessionState.ARCHIVED` | `"Archived"` (Terminal state) |
| `CaseState.ESCALATED` | `SessionState.ESCALATED` | `"Escalated"` |

### Verification of Discrepancies
- **`Verify` State**: The transition table in `docs/WORKFLOW_IMPLEMENTATION_PLAN.md` mentions `Verify` as a state (e.g. `Planning` -> `Verify` or `Drafting` -> `Verify`). However, no `Verify` state exists in `packages/domain/lifecycle.py`.
  - **Resolution**: Conceptually, "Verify" represents validation tasks performed using intermediate guardrails and citation verification tools (like `verify_citation.py`) while the case remains in the `Planning` or `Drafting` state, or as part of transitioning to `Review`. Therefore, it does not have a distinct representation in `SessionState` or `CaseState`.
- **`ClarifyFacts` State**: Listed in the table as `ClarifyFacts (Intake)`. 
  - **Resolution**: This directly maps to `SessionState.INTAKE` (`CaseState.INTAKE`), where fact gathering and clarification take place.

### Proposed Code for `packages/workflow/state_machine.py`
```python
from enum import Enum
from packages.domain.lifecycle import CaseState, CaseLifecycle
from packages.domain.exceptions import InvalidStateTransitionError as DomainInvalidStateTransitionError
from packages.workflow.errors import InvalidStateTransitionError

class SessionState(str, Enum):
    OPEN = "Open"
    INTAKE = "Intake"
    RESEARCHING = "Researching"
    PLANNING = "Planning"
    DRAFTING = "Drafting"
    REVIEW = "Review"
    CLOSED = "Closed"
    ESCALATED = "Escalated"
    ARCHIVED = "Archived"

class WorkflowStateMachine:
    """Evaluates valid lifecycle state transitions by coordinating with domain layer rules."""

    @staticmethod
    def can_transition(current: SessionState, target: SessionState) -> bool:
        """Evaluate if the transition is allowed by CaseLifecycle rules."""
        try:
            current_case_state = CaseState(current.value)
            target_case_state = CaseState(target.value)
            CaseLifecycle.validate_transition(current_case_state, target_case_state)
            return True
        except (ValueError, DomainInvalidStateTransitionError):
            return False

    @staticmethod
    def transition(current: SessionState, target: SessionState) -> SessionState:
        """Performs transition, raising InvalidStateTransitionError if invalid."""
        if not WorkflowStateMachine.can_transition(current, target):
            raise InvalidStateTransitionError(
                f"Transition from {current.value} to {target.value} is not permitted."
            )
        return target
```

---

## 2. LoopDetector Design

The loop detector tracks consecutive repetitions of the same `AgentAction` (same tool name and arguments/parameters). If any action is scheduled consecutively 3 or more times, it triggers protection.

### Proposed Code for `packages/workflow/loop_detector.py`
```python
from typing import List, Dict, Any
from packages.workflow.errors import RunawayLoopError

class AgentAction:
    """Data class representing planned actions (normally initialized by WorkflowPlanner)."""
    def __init__(self, tool_name: str, parameters: Dict[str, Any], thought: str = ""):
        self.tool_name = tool_name
        self.parameters = parameters
        self.thought = thought

class LoopDetector:
    """Loop detector to identify repetitive/runaway loops in Agent Action execution sequences."""
    
    def __init__(self, limit: int = 3):
        self.limit = limit

    def check_for_loops(self, history: List[AgentAction]) -> None:
        """Analyzes a sequence of scheduled actions.
        
        Raises RunawayLoopError if the same action (same tool name and parameters)
        is repeated consecutively >= limit (default 3) times.
        """
        if len(history) < self.limit:
            return
            
        for i in range(len(history) - self.limit + 1):
            window = history[i:i + self.limit]
            first = window[0]
            is_loop = True
            for action in window[1:]:
                if action.tool_name != first.tool_name or action.parameters != first.parameters:
                    is_loop = False
                    break
            if is_loop:
                raise RunawayLoopError(
                    f"Runaway loop detected: tool '{first.tool_name}' "
                    f"with parameters {first.parameters} was executed "
                    f"consecutively {self.limit} times."
                )
```

---

## 3. Unit Test Design

### Test State Machine (`packages/workflow/tests/test_state_machine.py`)
```python
import unittest
from packages.workflow.state_machine import WorkflowStateMachine, SessionState
from packages.workflow.errors import InvalidStateTransitionError

class TestWorkflowStateMachine(unittest.TestCase):
    def test_valid_transitions(self):
        valid_transitions = [
            (SessionState.OPEN, SessionState.INTAKE),
            (SessionState.OPEN, SessionState.ARCHIVED),
            (SessionState.INTAKE, SessionState.RESEARCHING),
            (SessionState.INTAKE, SessionState.ESCALATED),
            (SessionState.RESEARCHING, SessionState.PLANNING),
            (SessionState.RESEARCHING, SessionState.ESCALATED),
            (SessionState.PLANNING, SessionState.DRAFTING),
            (SessionState.PLANNING, SessionState.REVIEW),
            (SessionState.PLANNING, SessionState.ESCALATED),
            (SessionState.DRAFTING, SessionState.REVIEW),
            (SessionState.REVIEW, SessionState.CLOSED),
            (SessionState.CLOSED, SessionState.ARCHIVED),
            (SessionState.ESCALATED, SessionState.REVIEW),
        ]
        for current, target in valid_transitions:
            with self.subTest(current=current, target=target):
                self.assertTrue(WorkflowStateMachine.can_transition(current, target))
                try:
                    WorkflowStateMachine.transition(current, target)
                except InvalidStateTransitionError as e:
                    self.fail(f"Valid transition raised exception: {e}")

    def test_invalid_transitions(self):
        invalid_transitions = [
            (SessionState.OPEN, SessionState.RESEARCHING),
            (SessionState.INTAKE, SessionState.CLOSED),
            (SessionState.CLOSED, SessionState.OPEN),
            (SessionState.ARCHIVED, SessionState.OPEN),
            (SessionState.REVIEW, SessionState.RESEARCHING),
        ]
        for current, target in invalid_transitions:
            with self.subTest(current=current, target=target):
                self.assertFalse(WorkflowStateMachine.can_transition(current, target))
                with self.assertRaises(InvalidStateTransitionError):
                    WorkflowStateMachine.transition(current, target)
```

### Test Loop Detector (`packages/workflow/tests/test_loop_detector.py`)
```python
import unittest
from packages.workflow.loop_detector import LoopDetector, AgentAction
from packages.workflow.errors import RunawayLoopError

class TestLoopDetector(unittest.TestCase):
    def setUp(self):
        self.detector = LoopDetector()

    def test_no_loop_normal_sequence(self):
        actions = [
            AgentAction("search_laws", {"query": "RTI Act Section 6"}),
            AgentAction("search_judgments", {"query": "Supreme Court case"}),
            AgentAction("draft_rti", {"recipient": "PIO"})
        ]
        self.detector.check_for_loops(actions)

    def test_no_loop_intermittent_repetition(self):
        actions = [
            AgentAction("search_laws", {"query": "RTI Act"}),
            AgentAction("search_judgments", {"query": "court case"}),
            AgentAction("search_laws", {"query": "RTI Act"}),
            AgentAction("search_judgments", {"query": "court case"}),
            AgentAction("search_laws", {"query": "RTI Act"})
        ]
        self.detector.check_for_loops(actions)

    def test_no_loop_consecutive_less_than_three(self):
        actions = [
            AgentAction("search_laws", {"query": "RTI Act"}),
            AgentAction("search_laws", {"query": "RTI Act"}),
            AgentAction("search_judgments", {"query": "court case"})
        ]
        self.detector.check_for_loops(actions)

    def test_runaway_loop_consecutive_three_times(self):
        actions = [
            AgentAction("search_laws", {"query": "RTI Act"}),
            AgentAction("search_laws", {"query": "RTI Act"}),
            AgentAction("search_laws", {"query": "RTI Act"})
        ]
        with self.assertRaises(RunawayLoopError):
            self.detector.check_for_loops(actions)

    def test_runaway_loop_in_larger_history(self):
        actions = [
            AgentAction("ask_user", {}),
            AgentAction("search_laws", {"query": "RTI Act"}),
            AgentAction("search_laws", {"query": "RTI Act"}),
            AgentAction("search_laws", {"query": "RTI Act"}),
            AgentAction("draft_rti", {})
        ]
        with self.assertRaises(RunawayLoopError):
            self.detector.check_for_loops(actions)

    def test_parameter_mismatch_no_loop(self):
        actions = [
            AgentAction("search_laws", {"query": "RTI Act Section 6"}),
            AgentAction("search_laws", {"query": "RTI Act Section 7"}),
            AgentAction("search_laws", {"query": "RTI Act Section 8"})
        ]
        self.detector.check_for_loops(actions)
```
