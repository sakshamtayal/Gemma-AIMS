class WorkflowException(Exception):
    """Base exception for all workflow-related errors."""
    pass


class ConfigurationError(WorkflowException):
    """Raised when there is a configuration error."""
    pass


class StateMachineError(WorkflowException):
    """Base exception for state machine related errors."""
    pass


class InvalidStateTransitionError(StateMachineError):
    """Raised when an invalid transition between states is attempted."""
    pass


class StateRecoveryError(StateMachineError):
    """Raised when the state machine fails to recover from an error state."""
    pass


class LoopDetectionError(WorkflowException):
    """Base exception for loop detection errors."""
    pass


class RunawayLoopError(LoopDetectionError):
    """Raised when a runaway loop (repetitive actions) is detected."""
    pass


class MaxStepsExceededError(LoopDetectionError):
    """Raised when the maximum number of steps allowed is exceeded."""
    pass


class ToolError(WorkflowException):
    """Base exception for tool-related errors."""
    pass


class ToolRegistrationError(ToolError):
    """Raised when tool registration fails."""
    pass


class ToolExecutionError(ToolError):
    """Base exception for errors occurring during tool execution."""
    pass


class ToolNotFoundError(ToolExecutionError):
    """Raised when a requested tool cannot be found in the registry."""
    pass


class ToolParameterError(ToolExecutionError):
    """Raised when tool parameter validation fails."""
    pass


class ToolTimeoutError(ToolExecutionError):
    """Raised when tool execution times out."""
    pass


class PlannerError(WorkflowException):
    """Base exception for planner-related errors."""
    pass


class PromptFormattingError(PlannerError):
    """Raised when formatting a prompt fails."""
    pass


class ActionParsingError(PlannerError):
    """Raised when parsing a planned action fails."""
    pass


class ProposalParsingError(PlannerError):
    """Raised when parsing a proposal fails."""
    pass


class ExecutionLimitError(WorkflowException):
    """Base exception for execution limit-related errors."""
    pass


class TimeoutError(ExecutionLimitError):
    """Raised when the execution times out (e.g. orchestration timeout)."""
    pass
