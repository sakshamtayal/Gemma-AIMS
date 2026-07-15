"""Llama.cpp model adapter implementation.

Refactored (BF-3) to inherit from BaseHTTPAdapter — only payload construction
and response extraction remain llama.cpp-specific. The retry, timeout,
JSON parsing, schema validation, and latency measurement all live in the
shared base class.
"""

from typing import Any, Dict, Optional

from pydantic import BaseModel

from packages.ai.adapters.base import BaseHTTPAdapter
from packages.ai.adapters.gbnf import generate_gbnf


class LlamaCppAdapter(BaseHTTPAdapter):
    """Adapter for communicating with a local llama.cpp server endpoint."""

    def _build_payload(
        self,
        prompt: str,
        response_schema: Optional[type[BaseModel]],
        temperature: float,
        max_tokens: int,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "prompt": prompt,
            "temperature": temperature,
            "n_predict": max_tokens,
        }
        if response_schema is not None:
            grammar = generate_gbnf(response_schema)
            payload["grammar"] = grammar
        return payload

    def _extract_response(
        self,
        data: Dict[str, Any],
        response_schema: Optional[type[BaseModel]],
        prompt: str,
    ) -> tuple[str, int, int]:
        raw_output = data.get("content", "")
        timings = data.get("timings", {})
        input_tokens = timings.get("prompt_n")
        output_tokens = timings.get("predicted_n")
        if input_tokens is None or output_tokens is None:
            fb_in, fb_out = self._fallback_tokens(prompt, raw_output)
            if input_tokens is None:
                input_tokens = fb_in
            if output_tokens is None:
                output_tokens = fb_out
        return raw_output, input_tokens, output_tokens
