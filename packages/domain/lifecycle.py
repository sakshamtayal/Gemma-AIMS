from enum import Enum
from typing import Set, Dict
from packages.domain.exceptions import InvalidStateTransitionError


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


class CaseLifecycle:
    """Validator for Case lifecycle transitions.
    
    Maps to user flow stages (docs/USER_FLOW.md):
      OPEN → INTAKE (fact collection) → RESEARCHING (legal research) → 
      PLANNING (strategy generation) → DRAFTING (document drafting) → 
      REVIEW (trust report + user review) → CLOSED → ARCHIVED
    
    ESCALATED state handles the escalation-to-human-help path from 
    INTAKE, RESEARCHING, or PLANNING. From ESCALATED → REVIEW → CLOSED.
    ARCHIVED is terminal.
    """
    
    # State transitions mapped from docs/DOMAIN_MODEL.md and docs/USER_FLOW.md
    # F7: PLANNING may skip DRAFTING and go directly to REVIEW (per USER_FLOW.md
    # which allows a Strategy to proceed to verification without drafting).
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

    @classmethod
    def validate_transition(cls, current_state: CaseState, next_state: CaseState) -> None:
        """Validates if transitioning from current_state to next_state is valid.
        
        Raises InvalidStateTransitionError if not allowed.
        """
        allowed = cls.ALLOWED_TRANSITIONS.get(current_state, set())
        if next_state not in allowed:
            raise InvalidStateTransitionError(
                f"Transition from {current_state.value} to {next_state.value} is not permitted."
            )
