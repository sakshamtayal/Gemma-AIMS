"""Inference engine with primary/fallback selector adapter routing."""

import logging
from typing import Optional
from pydantic import BaseModel

from packages.ai.interfaces import AIModelAdapter, AIResponse, AIRequest
from packages.ai.prompt import PromptBuilder
from packages.ai.errors import (
    InferenceTimeoutError,
    BackendFallbackExhaustedError,
    AIException,
    ConfigurationError,
)

logger = logging.getLogger("nyayabot.ai.engine")


# Exceptions that should NOT trigger fallback (caller error, not transient).
# These will fail on the fallback too, so retrying is wasted work.
_NON_TRANSIENT_EXCEPTIONS = (ConfigurationError,)


class InferenceEngine:
    """Coordinating engine that queries a primary adapter and falls back on failure."""

    def __init__(
        self,
        primary_adapter: AIModelAdapter,
        fallback_adapter: Optional[AIModelAdapter] = None,
        prompt_builder: Optional[PromptBuilder] = None,
    ):
        self.primary_adapter = primary_adapter
        self.fallback_adapter = fallback_adapter
        self.prompt_builder = prompt_builder or PromptBuilder()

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
        except _NON_TRANSIENT_EXCEPTIONS:
            # Configuration errors are not transient — do not fall back.
            raise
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

    async def complete_from_request(self, request: AIRequest) -> AIResponse:
        """Execute a structured AIRequest through the prompt builder and engine.

        Renders the system_instruction template with action_context and user_query,
        then dispatches the assembled prompt to the primary adapter (with fallback).
        Token budget is enforced by PromptBuilder before any network call.
        """
        # Render the prompt from the template name + context fields.
        # The action_context carries the Case projection; user_query is the
        # latest citizen input (optional). History is empty for one-shot
        # requests; callers with multi-turn context should pass history
        # via a separate method or extend AIRequest in a future revision.
        context = {
            "action_context": request.action_context,
            "user_query": request.user_query or "",
            "case_id": request.case_id,
        }
        prompt = self.prompt_builder.render(
            template_name=request.system_instruction,
            context=context,
            history=[],
            max_tokens=request.max_tokens,
        )
        return await self.complete(
            prompt=prompt,
            response_schema=request.response_schema,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
        )
