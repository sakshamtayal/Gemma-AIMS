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

__all__ = [
    "AIRequest",
    "AIResponse",
    "AIModelAdapter",
    "InferenceEngine",
    "AIException",
    "ConfigurationError",
    "InferenceTimeoutError",
    "ContextOverflowError",
    "ResponseParsingError",
    "BackendFallbackExhaustedError",
]
