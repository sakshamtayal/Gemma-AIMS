"""NyayaBot AI Reasoning Layer — Unified, offline-first AI reasoning client wrapper."""

from packages.ai.errors import (
    AIException,
    ConfigurationError,
    InferenceTimeoutError,
    ContextOverflowError,
    ResponseParsingError,
    BackendFallbackExhaustedError,
)
from packages.ai.interfaces import (
    AIRequest,
    AIResponse,
    AIModelAdapter,
)
from packages.ai.engine import InferenceEngine
from packages.ai.prompt import PromptBuilder, count_tokens

__all__ = [
    "AIRequest",
    "AIResponse",
    "AIModelAdapter",
    "InferenceEngine",
    "PromptBuilder",
    "count_tokens",
    "AIException",
    "ConfigurationError",
    "InferenceTimeoutError",
    "ContextOverflowError",
    "ResponseParsingError",
    "BackendFallbackExhaustedError",
]
