# Handoff Report — Explorer 2

## 1. Observation
We observed the following configurations, code, and documentation across the codebase:
1. **Case State Definitions** in `packages/domain/lifecycle.py` (lines 6-16):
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
2. **Case Transitions Map** in `packages/domain/lifecycle.py` (lines 34-44):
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
3. **Transition Validation Logic** in `packages/domain/lifecycle.py` (lines 47-57):
   ```python
   @classmethod
   def validate_transition(cls, current_state: CaseState, next_state: CaseState) -> None:
       allowed = cls.ALLOWED_TRANSITIONS.get(current_state, set())
       if next_state not in allowed:
           raise InvalidStateTransitionError(
               f"Transition from {current_state.value} to {next_state.value} is not permitted."
           )
   ```
4. **Transition Table** in `docs/WORKFLOW_IMPLEMENTATION_PLAN.md` Section 8 (lines 277-288):
   ```markdown
   | Initial State | Allowed Target States | Triggering Action/Command |
   |---|---|---|
   | `Open` | `Intake`, `Archived` | `create_case`, `delete_case` |
   | `Intake` | `Researching`, `Escalated` | `record_fact`, `request_research` |
   | `Researching` | `Planning`, `Escalated` | `select_strategy` |
   | `Planning` | `Drafting`, `Verify`, `Escalated` | `request_draft`, `verify_citation` |
   | `Drafting` | `Verify`, `Review` | `request_draft`, `approve_export` |
   | `Verify` | `ClarifyFacts` (Intake), `Drafting` | `verification_failed`, `record_fact` |
   | `Review` | `Closed` | `approve_export` |
   | `Escalated` | `Review` | Human review intervention |
   | `Closed` | `Archived` | `delete_case` |
   ```
5. **Exceptions Hierarchy** in `packages/workflow/errors.py`:
   - `InvalidStateTransitionError(StateMachineError)` is defined on lines 16-18:
     ```python
     class InvalidStateTransitionError(StateMachineError):
         """Raised when an invalid transition between states is attempted."""
         pass
     ```
   - `RunawayLoopError(LoopDetectionError)` is defined on lines 31-33:
     ```python
     class RunawayLoopError(LoopDetectionError):
         """Raised when a runaway loop (repetitive actions) is detected."""
         pass
     ```
6. **Workspace Test Runner**:
   Running the test suite using Python's `unittest` module completes successfully:
   `python3 -m unittest discover -s packages/workflow/tests/`
   Output: `Ran 5 tests in 0.003s \n\n OK`

---

## 2. Logic Chain
1. We compared `CaseState` and `CaseLifecycle` in `packages/domain/lifecycle.py` with `docs/DOMAIN_MODEL.md` and the transition table in `docs/WORKFLOW_IMPLEMENTATION_PLAN.md`.
2. The domain-level implementation in `packages/domain/lifecycle.py` defines the official transitions between 9 core states.
3. The transition table in `docs/WORKFLOW_IMPLEMENTATION_PLAN.md` contains two additional entries: `Verify` (as a state) and `ClarifyFacts` (as a state).
4. Since `Verify` and `ClarifyFacts` do not exist in the `CaseState` enum (established by `packages/domain/lifecycle.py` and `docs/DOMAIN_MODEL.md`), they cannot be instantiated as valid `CaseState` or `SessionState` values.
5. Therefore, we reason that `"ClarifyFacts"` maps conceptually to the `Intake` state (where user input is gathered to clarify facts), and `"Verify"` is not a state itself, but rather a verification process step executed using intermediate/output guardrails and `verify_citation` tools while remaining in the `Planning` or `Drafting` states.
6. The state machine `WorkflowStateMachine` should define `SessionState` (inheriting from `str` and `Enum`) matching the 9 core states, and implement `can_transition(current, target)` and `transition(current, target)` by mapping and delegating to `CaseLifecycle.validate_transition()` to reuse core domain rules.
7. The `LoopDetector` needs to check sequences of scheduled `AgentAction` objects. If consecutive repetitions of the same action (matching `tool_name` and `parameters` dictionary) are $\ge 3$, it must raise the workflow package's `RunawayLoopError`.
8. The threshold parameter `limit` should default to `3` (referencing `WorkflowConfig.loop_detection_window` which is set to `3` in `packages/workflow/config.py`).
9. A sliding window search across the entire history sequence is mathematically sound and guarantees that any occurrence of $\ge 3$ consecutive identical actions is flagged, even when resuming/reconstructing from transaction logs.

---

## 3. Caveats
- We assume that the `AgentAction` class (used to represent elements in the history sequence for loop detection) will be defined inside `packages/workflow/planner.py` as detailed in the plans, or defined locally in `loop_detector.py` and imported accordingly. We have provided `AgentAction` within the loop detector design to keep it fully self-contained.
- The unit tests rely on importing from `packages/workflow/state_machine.py` and `packages/workflow/loop_detector.py` which are currently stubs. They must be populated with our designs to execute.

---

## 4. Conclusion
Milestone 2 can be fully realized by implementing:
1. `WorkflowStateMachine` in `packages/workflow/state_machine.py` reusing `packages/domain/lifecycle.py`'s validator rules.
2. `LoopDetector` in `packages/workflow/loop_detector.py` using a sliding window size threshold (defaulting to 3).
3. The accompanying unit tests `test_state_machine.py` and `test_loop_detector.py` in `packages/workflow/tests/`.

---

## 5. Verification Method
To verify the implementation once coded:
1. Run the test command:
   ```bash
   python3 -m unittest discover -s packages/workflow/tests/
   ```
2. Verify that all stubs run successfully, confirming:
   - Valid lifecycle transitions return `True` (and transition without exception).
   - Prohibited transitions return `False` and raise `packages.workflow.errors.InvalidStateTransitionError`.
   - The loop detector triggers a `RunawayLoopError` if and only if $\ge 3$ identical tool execution actions are consecutive.
3. Check code compliance with `test_boundary.py` by verifying no imports are made to `packages.api` or `packages.ui`.
