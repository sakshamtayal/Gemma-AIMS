# Handoff Report — Explorer 1

## 1. Observation
We observed the following state and transition rules across the domain and specification files:
* **Case states definition**: `packages/domain/lifecycle.py` (lines 6-15) defines `CaseState` string Enum members: `OPEN`, `INTAKE`, `RESEARCHING`, `PLANNING`, `DRAFTING`, `REVIEW`, `CLOSED`, `ARCHIVED`, `ESCALATED`.
* **State transition rules**: `packages/domain/lifecycle.py` (lines 34-44) maps allowable target states under `CaseLifecycle.ALLOWED_TRANSITIONS`:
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
* **Exception classes definition**: `packages/workflow/errors.py` (lines 16-18, 31-33) defines `InvalidStateTransitionError` under `StateMachineError`, and `RunawayLoopError` under `LoopDetectionError`.
* **Specification discrepancy**: `docs/WORKFLOW_IMPLEMENTATION_PLAN.md` (Section 8) includes transition entries for `Verify` and `ClarifyFacts` states which do not exist in the domain codebase.
* **Test runner confirmation**: Running `python -m unittest discover -s packages/workflow/tests` successfully discovers and runs 5 tests, resulting in `OK`.

---

## 2. Logic Chain
1. Since the `Case` aggregate root (defined in `packages/domain/entities.py`) uses `CaseLifecycle.validate_transition` to validate state changes and raises a domain `InvalidStateTransitionError` if validation fails, the workflow layer must align exactly with the state machine allowed transitions defined in `packages/domain/lifecycle.py` to prevent runtime failures.
2. Conceptual states such as `Verify` and `ClarifyFacts` listed in `docs/WORKFLOW_IMPLEMENTATION_PLAN.md` (Section 8) are obsolete or draft-specific. `WorkflowStateMachine` should not implement them as distinct states since they are not supported by the core domain definitions.
3. Therefore, `WorkflowStateMachine` must evaluate transitions using the actual domain model transition rules, mapping strings to `CaseState` enums for utility and robustness, and translating domain validation errors to workflow `InvalidStateTransitionError` exceptions.
4. For loop detection, a robust detection mechanism must identify repeated consecutively identical tool invocations (matching both name and parameter values) $\ge 3$ times (or configured by `WorkflowConfig.loop_detection_window`), supporting both dictionary and object representations of actions.
5. All test suites should leverage Python's standard `unittest` library to match the conventions of the existing codebase.

---

## 3. Caveats
* We assume that other parts of the workflow orchestrator (such as `Orchestrator` and `Planner` which are currently stubs) will pass actions as either dictionaries or objects matching the signature of `AgentAction` (from `docs/WORKFLOW_IMPLEMENTATION_PLAN.md`).
* The discrepancy between draft documentation and implemented domain states means downstream components must not expect state transitions named `Verify` or `ClarifyFacts`.

---

## 4. Conclusion
We have completed the research and design for Milestone 2. 
- The state machine design uses `packages/domain/lifecycle.py` as the canonical source of truth for states and transitions.
- The loop detector design supports consecutive repetition checks for dictionary and object representations of actions, scanning the entire sequence to protect against runaway behavior.
- We have provided the full proposed code for `state_machine.py`, `loop_detector.py`, `test_state_machine.py`, and `test_loop_detector.py` in `analysis.md`.
- No files have been created, modified, or deleted within the codebase.

---

## 5. Verification Method
1. Place the proposed `state_machine.py` and `loop_detector.py` in `packages/workflow/`.
2. Place the proposed `test_state_machine.py` and `test_loop_detector.py` in `packages/workflow/tests/`.
3. Run the test command:
   ```bash
   python -m unittest discover -s packages/workflow/tests
   ```
4. Confirm all tests (including the new tests) pass with an exit code of 0.
