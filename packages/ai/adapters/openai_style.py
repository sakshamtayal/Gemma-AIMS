"""OpenAI compatible model adapter implementation for Ollama, vLLM, etc."""

import asyncio
import json
import time
from typing import Optional
import requests
from pydantic import BaseModel, ValidationError
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from packages.ai.interfaces import AIModelAdapter, AIResponse
from packages.ai.errors import InferenceTimeoutError, ResponseParsingError, AIException
from packages.ai.prompt import count_tokens


class OpenAIStyleAdapter(AIModelAdapter):
    """Adapter for communicating with an OpenAI-style endpoint."""

    def __init__(
        self,
        endpoint_url: str,
        model_name: str,
        timeout_connect: float = 5.0,
        timeout_read: float = 30.0,
        max_retries: int = 3,
    ):
        self.endpoint_url = endpoint_url
        self.model_name = model_name
        self.timeout_connect = timeout_connect
        self.timeout_read = timeout_read
        self.max_retries = max_retries

    def count_tokens(self, text: str) -> int:
        return count_tokens(text)

    async def complete(
        self,
        prompt: str,
        response_schema: Optional[type[BaseModel]] = None,
        temperature: float = 0.1,
        max_tokens: int = 1024,
    ) -> AIResponse:
        payload = {
            "model": self.model_name,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        if response_schema is not None:
            # Construct standard JSON schema response_format
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": response_schema.__name__,
                    "strict": True,
                    "schema": response_schema.model_json_schema(),
                },
            }

        headers = {"Content-Type": "application/json"}

        @retry(
            reraise=True,
            stop=stop_after_attempt(self.max_retries),
            wait=wait_exponential(multiplier=1, min=2, max=10),
            retry=retry_if_exception_type((requests.exceptions.ConnectionError, requests.exceptions.ChunkedEncodingError)),
        )
        def _post_request():
            try:
                response = requests.post(
                    self.endpoint_url,
                    json=payload,
                    headers=headers,
                    timeout=(self.timeout_connect, self.timeout_read),
                )
                response.raise_for_status()
                return response
            except (requests.exceptions.ConnectionError, requests.exceptions.ChunkedEncodingError) as e:
                raise e
            except requests.exceptions.Timeout as e:
                raise InferenceTimeoutError(f"Inference request timed out: {e}") from e
            except requests.exceptions.RequestException as e:
                if e.response is not None and e.response.status_code >= 500:
                    raise requests.exceptions.ConnectionError(f"Server error {e.response.status_code}") from e
                raise AIException(f"Inference HTTP request failed: {e}") from e

        start_time = time.perf_counter()
        try:
            resp = await asyncio.to_thread(_post_request)
        except (InferenceTimeoutError, ResponseParsingError, AIException):
            raise
        except Exception as e:
            raise AIException(f"Unhandled adapter exception: {e}") from e
        latency_ms = (time.perf_counter() - start_time) * 1000.0

        try:
            data = resp.json()
        except ValueError as e:
            raise ResponseParsingError(f"Response body is not valid JSON: {resp.text}") from e

        choices = data.get("choices", [])
        if not choices:
            raise ResponseParsingError(f"Malformed OpenAI response (missing choices): {data}")

        message = choices[0].get("message", {})
        raw_output = message.get("content", "")

        usage = data.get("usage", {})
        input_tokens = usage.get("prompt_tokens")
        if input_tokens is None:
            input_tokens = self.count_tokens(prompt)

        output_tokens = usage.get("completion_tokens")
        if output_tokens is None:
            output_tokens = self.count_tokens(raw_output)

        parsed_proposal = None
        matched_schema_name = None

        if response_schema is not None:
            matched_schema_name = response_schema.__name__
            try:
                clean_output = raw_output.strip()
                parsed_json = json.loads(clean_output)
                validated_model = response_schema.model_validate(parsed_json)
                parsed_proposal = validated_model.model_dump()
            except (ValueError, ValidationError) as e:
                raise ResponseParsingError(
                    f"OpenAI-style output failed schema validation: {e}. Output was: {raw_output}"
                ) from e

        return AIResponse(
            raw_output=raw_output,
            parsed_proposal=parsed_proposal,
            input_tokens_used=input_tokens,
            output_tokens_used=output_tokens,
            matched_schema_name=matched_schema_name,
            latency_ms=latency_ms,
        )
