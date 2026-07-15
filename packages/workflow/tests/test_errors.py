import unittest
from packages.workflow.errors import (
    WorkflowException,
    ConfigurationError,
    StateMachineError,
    InvalidStateTransitionError,
    StateRecoveryError,
    LoopDetectionError,
    RunawayLoopError,
    MaxStepsExceededError,
    ToolError,
    ToolRegistrationError,
    ToolExecutionError,
    ToolNotFoundError,
    ToolParameterError,
    ToolTimeoutError,
    PlannerError,
    PromptFormattingError,
    ActionParsingError,
    ProposalParsingError,
    ExecutionLimitError,
    TimeoutError
)

class TestWorkflowErrors(unittest.TestCase):
    def test_workflow_exception(self):
        with self.assertRaises(WorkflowException):
            raise WorkflowException("test")

    def test_configuration_error(self):
        with self.assertRaises(WorkflowException):
            raise ConfigurationError("test")

    def test_state_machine_error(self):
        with self.assertRaises(WorkflowException):
            raise StateMachineError("test")

    def test_invalid_state_transition_error(self):
        with self.assertRaises(StateMachineError):
            raise InvalidStateTransitionError("test")

    def test_state_recovery_error(self):
        with self.assertRaises(StateMachineError):
            raise StateRecoveryError("test")

    def test_loop_detection_error(self):
        with self.assertRaises(WorkflowException):
            raise LoopDetectionError("test")

    def test_runaway_loop_error(self):
        with self.assertRaises(LoopDetectionError):
            raise RunawayLoopError("test")

    def test_max_steps_exceeded_error(self):
        with self.assertRaises(LoopDetectionError):
            raise MaxStepsExceededError("test")

    def test_tool_error(self):
        with self.assertRaises(WorkflowException):
            raise ToolError("test")

    def test_tool_registration_error(self):
        with self.assertRaises(ToolError):
            raise ToolRegistrationError("test")

    def test_tool_execution_error(self):
        with self.assertRaises(ToolError):
            raise ToolExecutionError("test")

    def test_tool_not_found_error(self):
        with self.assertRaises(ToolExecutionError):
            raise ToolNotFoundError("test")

    def test_tool_parameter_error(self):
        with self.assertRaises(ToolExecutionError):
            raise ToolParameterError("test")

    def test_tool_timeout_error(self):
        with self.assertRaises(ToolExecutionError):
            raise ToolTimeoutError("test")

    def test_planner_error(self):
        with self.assertRaises(WorkflowException):
            raise PlannerError("test")

    def test_prompt_formatting_error(self):
        with self.assertRaises(PlannerError):
            raise PromptFormattingError("test")

    def test_action_parsing_error(self):
        with self.assertRaises(PlannerError):
            raise ActionParsingError("test")

    def test_proposal_parsing_error(self):
        with self.assertRaises(PlannerError):
            raise ProposalParsingError("test")

    def test_execution_limit_error(self):
        with self.assertRaises(WorkflowException):
            raise ExecutionLimitError("test")

    def test_timeout_error(self):
        with self.assertRaises(ExecutionLimitError):
            raise TimeoutError("test")

if __name__ == "__main__":
    unittest.main()
