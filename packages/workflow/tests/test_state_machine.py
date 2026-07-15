import unittest
from packages.workflow.state_machine import SessionState, WorkflowStateMachine
from packages.workflow.errors import InvalidStateTransitionError
from packages.domain.lifecycle import CaseState


class TestWorkflowStateMachine(unittest.TestCase):
    def test_session_state_mapping_open(self):
        self.assertEqual(WorkflowStateMachine.to_case_state(SessionState.OPEN), CaseState.OPEN)

    def test_session_state_mapping_intake(self):
        self.assertEqual(WorkflowStateMachine.to_case_state(SessionState.INTAKE), CaseState.INTAKE)

    def test_session_state_mapping_researching(self):
        self.assertEqual(WorkflowStateMachine.to_case_state(SessionState.RESEARCHING), CaseState.RESEARCHING)

    def test_session_state_mapping_planning(self):
        self.assertEqual(WorkflowStateMachine.to_case_state(SessionState.PLANNING), CaseState.PLANNING)

    def test_session_state_mapping_drafting(self):
        self.assertEqual(WorkflowStateMachine.to_case_state(SessionState.DRAFTING), CaseState.DRAFTING)

    def test_session_state_mapping_review(self):
        self.assertEqual(WorkflowStateMachine.to_case_state(SessionState.REVIEW), CaseState.REVIEW)

    def test_session_state_mapping_closed(self):
        self.assertEqual(WorkflowStateMachine.to_case_state(SessionState.CLOSED), CaseState.CLOSED)

    def test_transition_open_to_intake(self):
        self.assertTrue(WorkflowStateMachine.can_transition(SessionState.OPEN, SessionState.INTAKE))
        self.assertEqual(WorkflowStateMachine.transition(SessionState.OPEN, SessionState.INTAKE), SessionState.INTAKE)

    def test_transition_intake_to_researching(self):
        self.assertTrue(WorkflowStateMachine.can_transition(SessionState.INTAKE, SessionState.RESEARCHING))

    def test_transition_researching_to_planning(self):
        self.assertTrue(WorkflowStateMachine.can_transition(SessionState.RESEARCHING, SessionState.PLANNING))

    def test_transition_planning_to_drafting(self):
        self.assertTrue(WorkflowStateMachine.can_transition(SessionState.PLANNING, SessionState.DRAFTING))

    def test_transition_drafting_to_review(self):
        self.assertTrue(WorkflowStateMachine.can_transition(SessionState.DRAFTING, SessionState.REVIEW))

    def test_transition_review_to_closed(self):
        self.assertTrue(WorkflowStateMachine.can_transition(SessionState.REVIEW, SessionState.CLOSED))

    def test_invalid_transition_open_to_closed(self):
        self.assertFalse(WorkflowStateMachine.can_transition(SessionState.OPEN, SessionState.CLOSED))
        with self.assertRaises(InvalidStateTransitionError):
            WorkflowStateMachine.transition(SessionState.OPEN, SessionState.CLOSED)

    def test_invalid_transition_drafting_to_open(self):
        self.assertFalse(WorkflowStateMachine.can_transition(SessionState.DRAFTING, SessionState.OPEN))
        with self.assertRaises(InvalidStateTransitionError):
            WorkflowStateMachine.transition(SessionState.DRAFTING, SessionState.OPEN)

    def test_invalid_transition_closed_to_any(self):
        self.assertFalse(WorkflowStateMachine.can_transition(SessionState.CLOSED, SessionState.OPEN))
        with self.assertRaises(InvalidStateTransitionError):
            WorkflowStateMachine.transition(SessionState.CLOSED, SessionState.OPEN)

if __name__ == "__main__":
    unittest.main()
