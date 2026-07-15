"""Inference engine with primary/fallback selector adapter routing."""

import logging
from typing import Optional
from pydantic import BaseModel

from packages.ai.interfaces import AIModelAdapter, AIResponse
from packages.ai.errors import (
    InferenceTimeoutError,
    BackendFallbackExhaustedError,
    AIException,
)

logger = logging.getLogger("nyayabot.ai.engine")


class InferenceEngine:
    """Coordinating engine that queries a primary adapter and falls back on failure."""

    def __init__(
        self,
        primary_adapter: AIModelAdapter,
        fallback_adapter: Optional[AIModelAdapter] = None,
    ):
        self.primary_adapter = primary_adapter
        self.fallback_adapter = fallback_adapter

    def count_tokens(self, text: str) -> int:
        return self.primary_adapter.count_tokens(text)

    async def complete(
        self,
        prompt: str,
        response_schema: Optional[type[BaseModel]] = None,
        temperature: float = 0.1,
        max_tokens: int = 1024,
    ) -> AIResponse:
        try:
            return await self.primary_adapter.complete(
                prompt=prompt,
                response_schema=response_schema,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        except (InferenceTimeoutError, AIException) as primary_exc:
            if self.fallback_adapter is None:
                raise primary_exc

            logger.warning(
                f"Primary adapter failed ({primary_exc}). Attempting fallback adapter."
            )

            try:
                return await self.fallback_adapter.complete(
                    prompt=prompt,
                    response_schema=response_schema,
                    temperature=temperature,
                    max_tokens=max_tokens,
                )
            except Exception as fallback_exc:
                raise BackendFallbackExhaustedError(
                    f"Both primary and fallback adapters failed. "
                    f"Primary error: {primary_exc}. Fallback error: {fallback_exc}"
                ) from fallback_exc
