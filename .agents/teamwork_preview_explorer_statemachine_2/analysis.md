# Milestone 2: State Machine and Loop Detector Design Analysis

## Executive Summary
Milestone 2 details the design and implementation specifications for the `WorkflowStateMachine` and the `LoopDetector` in `packages/workflow`. 
Through a comprehensive investigation of the `packages/domain` package and the normative `docs/DOMAIN_MODEL.md`, we have reconciled discrepancies between high-level documentation and actual domain code (specifically, the conceptual states `"Verify"` and `"ClarifyFacts"`). 
We also design the `LoopDetector` to prevent runaway/infinite loops of consecutive identical tool actions by raising `RunawayLoopError`.

---

## 1. Domain Alignment and State Machine Design

### Case State Mapping
Case states are defined as the `CaseState` enum in `packages/domain/lifecycle.py`. For the workflow package, these map 1-to-1 to `SessionState` defined in `packages/workflow/state_machine.py`:

| Domain State (`CaseState`) | Workflow State (`SessionState`) | String Value | Role in Lifecycle |
|---|---|---|---|
| `CaseState.OPEN` | `SessionState.OPEN` | `"Open"` | Initial starting state. |
| `CaseState.INTAKE` | `SessionState.INTAKE` | `"Intake"` | Citizen intake and fact collection. |
| `CaseState.RESEARCHING` | `SessionState.RESEARCHING` | `"Researching"` | statutory/judgment searches and RAG queries. |
| `CaseState.PLANNING` | `SessionState.PLANNING` | `"Planning"` | AI-driven strategy formulation. |
| `CaseState.DRAFTING` | `SessionState.DRAFTING` | `"Drafting"` | Document assembly/templating. |
| `CaseState.REVIEW` | `SessionState.REVIEW` | `"Review"` | Case trust assessment and human audit. |
| `CaseState.CLOSED` | `SessionState.CLOSED` | `"Closed"` | Completed case status. |
| `CaseState.ARCHIVED` | `SessionState.ARCHIVED` | `"Archived"` | Terminal case state (retention policy ready). |
| `CaseState.ESCALATED` | `SessionState.ESCALATED` | `"Escalated"` | Diverted to human intervention. |

### Reconciliation of Discrepancies
High-level documentation (specifically the transition table in `docs/WORKFLOW_IMPLEMENTATION_PLAN.md` Section 8) mentions conceptual states that do not exist in the domain-driven code:
1. **`Verify` State**:
   - *Observation*: Section 8's table lists transitions from `Planning` and `Drafting` to `Verify`, and from `Verify` to `ClarifyFacts`/`Drafting`.
   - *Discrepancy*: No `Verify` state exists in the `CaseState` enum or the state diagram in `docs/DOMAIN_MODEL.md`.
   - *Resolution*: "Verify" is a verification *step* (running `verify_citation.py` or intermediate guardrails) that occurs while the Case remains in the `Planning` or `Drafting` states, or during transition to `Review`. It is not a distinct aggregate state.
2. **`ClarifyFacts` State**:
   - *Observation*: Section 8's table lists `ClarifyFacts (Intake)`.
   - *Discrepancy*: No `ClarifyFacts` state exists in the domain code.
   - *Resolution*: It corresponds directly to `SessionState.INTAKE` / `CaseState.INTAKE`, representing the phase where the citizen refines facts.

### Design of `packages/workflow/state_machine.py`
The workflow state machine must coordinate with `packages/domain/lifecycle.py` to reuse the transition validation rules defined in `CaseLifecycle`. 

Proposed implementation:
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
    """Evaluates valid lifecycle transitions using the domain CaseLifecycle rules."""

    @staticmethod
    def can_transition(current: SessionState, target: SessionState) -> bool:
        """Evaluate if the transition is allowed by CaseLifecycle rules.
        
        Returns:
            bool: True if allowed, False otherwise.
        """
        try:
            current_case_state = CaseState(current.value)
            target_case_state = CaseState(target.value)
            CaseLifecycle.validate_transition(current_case_state, target_case_state)
            return True
        except (ValueError, DomainInvalidStateTransitionError):
            return False

    @staticmethod
    def transition(current: SessionState, target: SessionState) -> SessionState:
        """Performs transition validation.
        
        Raises:
            InvalidStateTransitionError: If the transition is not permitted.
            
        Returns:
            SessionState: The target state if the transition is valid.
        """
        if not WorkflowStateMachine.can_transition(current, target):
            raise InvalidStateTransitionError(
                f"Transition from {current.value} to {target.value} is not permitted."
            )
        return target
```

---

## 2. Loop Detector Design

The loop detector is responsible for catching repetitive/runaway loops in the ReAct execution loop (e.g. when the model schedules the same tool call with the same inputs continuously).

### Design Rules
- Monitors a sequence of scheduled `AgentAction` objects.
- If the same action (same `tool_name` and `parameters` dictionary) is repeated consecutively $\ge 3$ times, it raises a `RunawayLoopError`.
- The detection window size (default: 3) should be configurable and align with `WorkflowConfig.loop_detection_window`.
- Dictionary comparison in Python (`dict1 == dict2`) is order-independent and robust for comparing tool arguments.

### Design of `packages/workflow/loop_detector.py`

Proposed implementation:
```python
from typing import List, Dict, Any
from packages.workflow.errors import RunawayLoopError

class AgentAction:
    """Data class representing planned actions."""
    def __init__(self, tool_name: str, parameters: Dict[str, Any], thought: str = ""):
        self.tool_name = tool_name
        self.parameters = parameters
        self.thought = thought

class LoopDetector:
    """Loop detector to identify repetitive/runaway execution loops."""

    def __init__(self, limit: int = 3):
        self.limit = limit

    def check_for_loops(self, history: List[AgentAction]) -> None:
        """Analyzes a sequence of scheduled actions.
        
        Raises:
            RunawayLoopError: If the same action (same tool name and parameters)
                              is repeated consecutively >= self.limit times.
        """
        if len(history) < self.limit:
            return

        # Perform a sliding window check across the entire action history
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
This suite validates the correctness of the transition rules against the state chart, testing both allowed pathways and prohibited transitions.

Proposed implementation:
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
                    res = WorkflowStateMachine.transition(current, target)
                    self.assertEqual(res, target)
                except InvalidStateTransitionError as e:
                    self.fail(f"Valid transition {current.value} -> {target.value} raised exception: {e}")

    def test_invalid_transitions(self):
        invalid_transitions = [
            (SessionState.OPEN, SessionState.RESEARCHING),
            (SessionState.INTAKE, SessionState.CLOSED),
            (SessionState.CLOSED, SessionState.OPEN),
            (SessionState.ARCHIVED, SessionState.OPEN),
            (SessionState.REVIEW, SessionState.RESEARCHING),
            (SessionState.ARCHIVED, SessionState.REVIEW),
            (SessionState.CLOSED, SessionState.REVIEW),
        ]
        for current, target in invalid_transitions:
            with self.subTest(current=current, target=target):
                self.assertFalse(WorkflowStateMachine.can_transition(current, target))
                with self.assertRaises(InvalidStateTransitionError):
                    WorkflowStateMachine.transition(current, target)
```

### Test Loop Detector (`packages/workflow/tests/test_loop_detector.py`)
This suite validates the `LoopDetector`'s ability to trigger on consecutive identical operations while permitting non-repetitive or differently parameterized ones.

Proposed implementation:
```python
import unittest
from packages.workflow.loop_detector import LoopDetector, AgentAction
from packages.workflow.errors import RunawayLoopError

class TestLoopDetector(unittest.TestCase):
    def setUp(self):
        self.detector = LoopDetector(limit=3)

    def test_no_loop_normal_sequence(self):
        actions = [
            AgentAction("search_laws", {"query": "RTI Act Section 6"}),
            AgentAction("search_judgments", {"query": "Supreme Court case"}),
            AgentAction("draft_rti", {"recipient": "PIO"})
        ]
        # Should not raise any error
        self.detector.check_for_loops(actions)

    def test_no_loop_intermittent_repetition(self):
        actions = [
            AgentAction("search_laws", {"query": "RTI Act"}),
            AgentAction("search_judgments", {"query": "court case"}),
            AgentAction("search_laws", {"query": "RTI Act"}),
            AgentAction("search_judgments", {"query": "court case"}),
            AgentAction("search_laws", {"query": "RTI Act"})
        ]
        # Repeated but not consecutive >= 3 times
        self.detector.check_for_loops(actions)

    def test_no_loop_consecutive_less_than_limit(self):
        actions = [
            AgentAction("search_laws", {"query": "RTI Act"}),
            AgentAction("search_laws", {"query": "RTI Act"}),
            AgentAction("search_judgments", {"query": "court case"})
        ]
        # Repeated consecutively 2 times (< 3)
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
        # Identical tool name, but different parameters
        self.detector.check_for_loops(actions)

    def test_custom_limit_loop_detection(self):
        custom_detector = LoopDetector(limit=4)
        actions = [
            AgentAction("search_laws", {"query": "RTI Act"}),
            AgentAction("search_laws", {"query": "RTI Act"}),
            AgentAction("search_laws", {"query": "RTI Act"}),
        ]
        # 3 repetitions with limit=4 -> should pass
        custom_detector.check_for_loops(actions)
        
        # 4 repetitions with limit=4 -> should fail
        actions.append(AgentAction("search_laws", {"query": "RTI Act"}))
        with self.assertRaises(RunawayLoopError):
            custom_detector.check_for_loops(actions)
```
