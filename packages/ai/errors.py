"""AI Exception Hierarchy for NyayaBot.

These exception classes establish a standard, unified hierarchy for all
AI reasoning and adapter errors.
"""


class AIException(Exception):
    """Base exception for all packages/ai errors."""


class ConfigurationError(AIException):
    """Raised on missing model endpoints, mismatched formats, or invalid templates."""


class InferenceTimeoutError(AIException):
    """Raised when the backend adapter exceeds configured connect or read timeouts."""


class ContextOverflowError(AIException):
    """Raised prior to execution when token allocations exceed the model's safe capacity."""


class ResponseParsingError(AIException):
    """Raised when output fails schema validation or grammar structures are broken."""


class BackendFallbackExhaustedError(AIException):
    """Raised when both prime and fallback adapters fail all connection retries."""
