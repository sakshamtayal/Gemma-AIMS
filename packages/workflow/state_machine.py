from enum import Enum
from packages.domain.lifecycle import CaseLifecycle, CaseState
from packages.domain.exceptions import InvalidStateTransitionError as DomainInvalidStateTransitionError
from packages.workflow.errors import InvalidStateTransitionError as WorkflowInvalidStateTransitionError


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
    """State machine for workflow orchestration."""

    @staticmethod
    def can_transition(current: SessionState, target: SessionState) -> bool:
        """Validates if transitioning from current to target is allowed."""
        try:
            current_case = CaseState(current.value)
            target_case = CaseState(target.value)
            CaseLifecycle.validate_transition(current_case, target_case)
            return True
        except (ValueError, KeyError, DomainInvalidStateTransitionError):
            return False

    @staticmethod
    def transition(current: SessionState, target: SessionState) -> SessionState:
        """Transitions to the target state if valid, otherwise raises WorkflowInvalidStateTransitionError."""
        if WorkflowStateMachine.can_transition(current, target):
            return target
        raise WorkflowInvalidStateTransitionError(
            f"Transition from {current.value} to {target.value} is not permitted."
        )

    @staticmethod
    def to_case_state(session_state: SessionState) -> CaseState:
        """Maps a SessionState enum member to its corresponding CaseState."""
        try:
            return CaseState(session_state.value)
        except ValueError as e:
            raise WorkflowInvalidStateTransitionError(f"No corresponding CaseState for {session_state.value}") from e
