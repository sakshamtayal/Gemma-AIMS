# Handoff Report — Milestone 2 State Machine and Loop Detector Design

## 1. Observation
- **Exact File Paths & Content**:
  - `packages/domain/lifecycle.py`: Defines the `CaseState` enum and the validator class `CaseLifecycle`. The allowed states are:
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
    And transitions are defined via the `CaseLifecycle.ALLOWED_TRANSITIONS` dictionary.
  - `packages/workflow/errors.py` (lines 16-18, 31-33):
    ```python
    class InvalidStateTransitionError(StateMachineError):
        """Raised when an invalid transition between states is attempted."""
        pass
    ...
    class RunawayLoopError(LoopDetectionError):
        """Raised when a runaway loop (repetitive actions) is detected."""
        pass
    ```
  - `docs/WORKFLOW_IMPLEMENTATION_PLAN.md` (lines 274-288): The transition table contains states `Verify` and `ClarifyFacts (Intake)` which are not present in `CaseState` in `packages/domain/lifecycle.py`.
  - `packages/workflow/state_machine.py` and `packages/workflow/loop_detector.py`: Currently contain only basic placeholder classes with docstrings.

---

## 2. Logic Chain
- **Step 1**: The orchestrator relies on the domain layer (`Case`) to persist the aggregate state. Thus, workflow state transitions must map onto valid domain state transitions to avoid domain validation errors.
- **Step 2**: The transition table in `docs/WORKFLOW_IMPLEMENTATION_PLAN.md` uses the conceptual terms `Verify` and `ClarifyFacts`.
  - `ClarifyFacts` maps directly to `SessionState.INTAKE` (`CaseState.INTAKE`).
  - `Verify` does not exist as a `CaseState`. Since verification is performed by tools (e.g. `verify_citation.py`) and intermediate guardrails, the case state does not change to `Verify` but remains in `PLANNING` or `DRAFTING` during verification.
- **Step 3**: `WorkflowStateMachine` can therefore reuse/map `SessionState` to `CaseState` and delegate to `CaseLifecycle.validate_transition` to determine if a transition is valid.
- **Step 4**: For the loop detector, a sequence of scheduled actions represents a list of `AgentAction` objects. If consecutive identical actions (tool name and parameters) are repeated $\ge 3$ times, it means there exists some index $i$ where `history[i] == history[i+1] == history[i+2]`. Using a sliding window of size 3 verifies this condition and raises `RunawayLoopError` if it is met.

---

## 3. Caveats
- **Conceptual Transitions**: Assumes `Verify` is a conceptual flow phase and not an actual state transition on the `Case` aggregate. If `Verify` is required as a separate state in the future, it must first be added to `CaseState` in the `packages/domain` library.
- **State Name Matching**: Assumes `SessionState` and `CaseState` share the identical set of string values so that `CaseState(session_state.value)` maps them 1:1.

---

## 4. Conclusion
- The proposed implementation of `WorkflowStateMachine` resolves the differences between documented and actual domain states by wrapping `CaseLifecycle.validate_transition`.
- The proposed `LoopDetector` performs deep value comparison (`==` on dictionary parameters) over consecutive blocks of size 3 in the execution history to raise `RunawayLoopError`.
- Clean unit tests for both components have been designed and documented in `analysis.md` inside this agent's folder.

---

## 5. Verification Method
- To verify the state machine transitions and loop detector logic once the code is implemented, run the following test commands:
  - Run state machine tests:
    ```bash
    python -m unittest packages/workflow/tests/test_state_machine.py
    ```
  - Run loop detector tests:
    ```bash
    python -m unittest packages/workflow/tests/test_loop_detector.py
    ```
- **Invalidation Conditions**: If any transitions or states inside `packages/domain/lifecycle.py` change, the valid transitions and their tests must be updated accordingly.
