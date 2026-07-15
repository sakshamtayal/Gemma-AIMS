"""OpenAI compatible model adapter implementation for Ollama, vLLM, etc.

Refactored (BF-3) to inherit from BaseHTTPAdapter — only payload construction
and response extraction remain OpenAI-style-specific. The retry, timeout,
JSON parsing, schema validation, and latency measurement all live in the
shared base class.
"""

from typing import Any, Dict, Optional

from pydantic import BaseModel

from packages.ai.adapters.base import BaseHTTPAdapter


class OpenAIStyleAdapter(BaseHTTPAdapter):
    """Adapter for communicating with an OpenAI-style endpoint (Ollama, vLLM)."""

    def __init__(
        self,
        endpoint_url: str,
        model_name: str,
        timeout_connect: float = 5.0,
        timeout_read: float = 30.0,
        max_retries: int = 3,
        api_key: Optional[str] = None,
    ):
        super().__init__(
            endpoint_url=endpoint_url,
            timeout_connect=timeout_connect,
            timeout_read=timeout_read,
            max_retries=max_retries,
        )
        self.model_name = model_name
        self._api_key = api_key

    def _get_headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        return headers

    def _build_payload(
        self,
        prompt: str,
        response_schema: Optional[type[BaseModel]],
        temperature: float,
        max_tokens: int,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "model": self.model_name,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_schema is not None:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": response_schema.__name__,
                    "strict": True,
                    "schema": response_schema.model_json_schema(),
                },
            }
        return payload

    def _extract_response(
        self,
        data: Dict[str, Any],
        response_schema: Optional[type[BaseModel]],
        prompt: str,
    ) -> tuple[str, int, int]:
        choices = data.get("choices", [])
        if not choices:
            from packages.ai.errors import ResponseParsingError
            raise ResponseParsingError(
                f"Malformed OpenAI response (missing choices): {data}"
            )
        message = choices[0].get("message", {})
        raw_output = message.get("content", "")

        usage = data.get("usage", {})
        input_tokens = usage.get("prompt_tokens")
        output_tokens = usage.get("completion_tokens")
        if input_tokens is None or output_tokens is None:
            fb_in, fb_out = self._fallback_tokens(prompt, raw_output)
            if input_tokens is None:
                input_tokens = fb_in
            if output_tokens is None:
                output_tokens = fb_out
        return raw_output, input_tokens, output_tokens
