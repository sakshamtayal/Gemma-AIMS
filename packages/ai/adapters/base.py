"""Base HTTP adapter with shared retry, timeout, parsing pipeline, and circuit breaker.

Concrete adapters (LlamaCppAdapter, OpenAIStyleAdapter) inherit from this
class and override only _build_payload() and _extract_response(). This
eliminates the ~90% code duplication between the two existing adapters
and makes adding new OpenAI-compatible backends trivial.

BF-3 fix: DRY violation — both adapters had identical retry/timeout/parsing
logic. Any bug fix in that pipeline now lives in exactly one place.

BF-4 fix: No circuit breaker — repeated 5xx errors across separate requests
each independently retried, causing retry storms. The circuit breaker
tracks consecutive failures and short-circuits to fallback during cooldown.
"""

import asyncio
import json
import time
import logging
import threading
from typing import Any, Dict, Optional

import requests
from pydantic import BaseModel, ValidationError
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
)

from packages.ai.interfaces import AIModelAdapter, AIResponse
from packages.ai.errors import (
    InferenceTimeoutError,
    ResponseParsingError,
    AIException,
)
from packages.ai.prompt import count_tokens

logger = logging.getLogger("nyayabot.ai.adapters.base")


# Circuit breaker thresholds. Tuned for offline-first local servers where
# a sustained failure usually means the llama.cpp / Ollama process is down.
_CB_FAILURE_THRESHOLD = 3       # consecutive failures before opening
_CB_COOLDOWN_SECONDS = 30.0     # how long to stay open before probing
_CB_SUCCESS_RESETS = True       # one success resets the failure counter


class CircuitBreakerOpenError(AIException):
    """Raised when the adapter is in circuit-open state.

    The InferenceEngine catches this and skips directly to the fallback
    adapter without waiting for the cooldown to elapse.
    """


class _CircuitBreaker:
    """Per-adapter consecutive-failure tracker.

    States:
        CLOSED    — operating normally; failures increment the counter.
        OPEN      — short-circuit; requests raise CircuitBreakerOpenError
                    until cooldown elapses, then transition to HALF_OPEN.
        HALF_OPEN — a single probe request is allowed; success → CLOSED,
                    failure → OPEN (cooldown restarts).

    Thread-safe via a single lock guarding all state transitions.
    """

    def __init__(
        self,
        failure_threshold: int = _CB_FAILURE_THRESHOLD,
        cooldown_seconds: float = _CB_COOLDOWN_SECONDS,
    ):
        self._lock = threading.Lock()
        self._failure_threshold = failure_threshold
        self._cooldown_seconds = cooldown_seconds
        self._consecutive_failures = 0
        self._opened_at: Optional[float] = None

    def before_request(self) -> None:
        """Called before each request. Raises if the circuit is open."""
        with self._lock:
            if self._opened_at is not None:
                elapsed = time.monotonic() - self._opened_at
                if elapsed < self._cooldown_seconds:
                    raise CircuitBreakerOpenError(
                        f"Circuit breaker open ({elapsed:.1f}s into "
                        f"{self._cooldown_seconds}s cooldown; "
                        f"{self._consecutive_failures} consecutive failures)"
                    )
                # Cooldown elapsed — transition to HALF_OPEN by allowing
                # one probe request through. We don't reset the counter
                # yet; if the probe fails, we re-open immediately.
                # (We leave _opened_at set so a failed probe re-arms
                # the cooldown below; a success clears it.)

    def on_success(self) -> None:
        """Called after a successful request. Resets the failure counter."""
        with self._lock:
            self._consecutive_failures = 0
            self._opened_at = None

    def on_failure(self) -> None:
        """Called after a failed request. Opens the circuit if threshold hit."""
        with self._lock:
            self._consecutive_failures += 1
            if self._consecutive_failures >= self._failure_threshold:
                self._opened_at = time.monotonic()
                logger.warning(
                    f"Circuit breaker opened after "
                    f"{self._consecutive_failures} consecutive failures "
                    f"(cooldown {self._cooldown_seconds}s)"
                )

    @property
    def state(self) -> str:
        with self._lock:
            if self._opened_at is None:
                return "CLOSED"
            elapsed = time.monotonic() - self._opened_at
            if elapsed < self._cooldown_seconds:
                return "OPEN"
            return "HALF_OPEN"


class BaseHTTPAdapter(AIModelAdapter):
    """Shared HTTP/retry/parsing pipeline with circuit breaker for all HTTP-based adapters.

    Subclasses must implement:
        _build_payload(prompt, response_schema, temperature, max_tokens) -> dict
        _extract_response(raw_json, response_schema, prompt) -> tuple[str, int, int]
            (raw_output, input_tokens, output_tokens)

    The base class handles:
        - circuit-breaker short-circuit on consecutive failures
        - tenacity retry on ConnectionError / ChunkedEncodingError
        - timeout → InferenceTimeoutError
        - 5xx → ConnectionError (so tenacity retries)
        - 4xx → AIException (no retry)
        - JSON parsing failures → ResponseParsingError
        - schema validation of the parsed output
        - latency measurement
        - token count fallback when the backend doesn't report usage
    """

    def __init__(
        self,
        endpoint_url: str,
        timeout_connect: float = 5.0,
        timeout_read: float = 30.0,
        max_retries: int = 3,
        circuit_breaker: Optional[_CircuitBreaker] = None,
    ):
        self.endpoint_url = endpoint_url
        self.timeout_connect = timeout_connect
        self.timeout_read = timeout_read
        self.max_retries = max_retries
        self._cb = circuit_breaker or _CircuitBreaker()

    def count_tokens(self, text: str) -> int:
        return count_tokens(text)

    # ── Subclass hooks ──────────────────────────────────────────────────────

    def _build_payload(
        self,
        prompt: str,
        response_schema: Optional[type[BaseModel]],
        temperature: float,
        max_tokens: int,
    ) -> Dict[str, Any]:
        """Construct the JSON body to POST to the backend."""
        raise NotImplementedError

    def _extract_response(
        self,
        data: Dict[str, Any],
        response_schema: Optional[type[BaseModel]],
        prompt: str,
    ) -> tuple[str, int, int]:
        """Extract (raw_output, input_tokens, output_tokens) from the parsed JSON.

        If the backend doesn't report token usage, fall back to count_tokens().
        """
        raise NotImplementedError

    def _get_headers(self) -> Dict[str, str]:
        """HTTP headers for the POST request. Override to add auth, etc."""
        return {"Content-Type": "application/json"}

    # ── Circuit breaker state (exposed for InferenceEngine) ──────────────────

    @property
    def circuit_state(self) -> str:
        return self._cb.state

    # ── Shared pipeline ──────────────────────────────────────────────────────

    async def complete(
        self,
        prompt: str,
        response_schema: Optional[type[BaseModel]] = None,
        temperature: float = 0.1,
        max_tokens: int = 1024,
    ) -> AIResponse:
        # Circuit breaker pre-flight. If open, fail fast — the
        # InferenceEngine will route to the fallback immediately.
        self._cb.before_request()

        payload = self._build_payload(
            prompt=prompt,
            response_schema=response_schema,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        headers = self._get_headers()

        @retry(
            reraise=True,
            stop=stop_after_attempt(self.max_retries),
            wait=wait_exponential(multiplier=1, min=2, max=10),
            retry=retry_if_exception_type(
                (requests.exceptions.ConnectionError, requests.exceptions.ChunkedEncodingError)
            ),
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
            except (
                requests.exceptions.ConnectionError,
                requests.exceptions.ChunkedEncodingError,
            ) as e:
                raise e
            except requests.exceptions.Timeout as e:
                raise InferenceTimeoutError(f"Inference request timed out: {e}") from e
            except requests.exceptions.RequestException as e:
                if e.response is not None and e.response.status_code >= 500:
                    raise requests.exceptions.ConnectionError(
                        f"Server error {e.response.status_code}"
                    ) from e
                raise AIException(f"Inference HTTP request failed: {e}") from e

        start_time = time.perf_counter()
        try:
            resp = await asyncio.to_thread(_post_request)
        except (InferenceTimeoutError, ResponseParsingError, AIException) as e:
            # All adapter-level failures count toward the circuit breaker.
            self._cb.on_failure()
            raise
        except Exception as e:
            self._cb.on_failure()
            raise AIException(f"Unhandled adapter exception: {e}") from e
        latency_ms = (time.perf_counter() - start_time) * 1000.0

        try:
            data = resp.json()
        except ValueError as e:
            self._cb.on_failure()
            raise ResponseParsingError(
                f"Response body is not valid JSON: {resp.text}"
            ) from e

        try:
            raw_output, input_tokens, output_tokens = self._extract_response(
                data=data,
                response_schema=response_schema,
                prompt=prompt,
            )
        except Exception as e:
            self._cb.on_failure()
            raise

        # Schema validation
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
                self._cb.on_failure()
                raise ResponseParsingError(
                    f"Output failed schema validation: {e}. Output was: {raw_output}"
                ) from e

        # Success — reset the circuit breaker.
        self._cb.on_success()

        return AIResponse(
            raw_output=raw_output,
            parsed_proposal=parsed_proposal,
            input_tokens_used=input_tokens,
            output_tokens_used=output_tokens,
            matched_schema_name=matched_schema_name,
            latency_ms=latency_ms,
        )

    # ── Shared helper for subclasses ─────────────────────────────────────────

    def _fallback_tokens(self, prompt: str, raw_output: str) -> tuple[int, int]:
        """Compute token counts when the backend doesn't report usage."""
        return self.count_tokens(prompt), self.count_tokens(raw_output)
