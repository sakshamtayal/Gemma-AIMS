"""Regression tests for the four blocking findings from the Milestone 2 review.

BF-1: AIRequest was exported but unused — InferenceEngine now exposes
      complete_from_request() that consumes AIRequest.
BF-2: Token budget hardcoded to 2048 — PromptBuilder now accepts a
      configurable context_window (default 8192).
BF-3: DRY violation — both adapters shared ~90% identical code; now
      both inherit from BaseHTTPAdapter.
BF-4: No circuit breaker — repeated 5xx errors retried forever; now
      _CircuitBreaker opens after N consecutive failures and
      short-circuits subsequent requests.
"""

import asyncio
import unittest
from unittest.mock import MagicMock, patch

from packages.ai import (
    AIRequest,
    AIResponse,
    InferenceEngine,
    PromptBuilder,
    count_tokens,
)
from packages.ai.adapters.base import (
    BaseHTTPAdapter,
    _CircuitBreaker,
    CircuitBreakerOpenError,
)
from packages.ai.adapters.llama_cpp import LlamaCppAdapter
from packages.ai.adapters.openai_style import OpenAIStyleAdapter
from packages.ai.errors import (
    AIException,
    BackendFallbackExhaustedError,
    ContextOverflowError,
    InferenceTimeoutError,
)
from pydantic import BaseModel


class TestSchema(BaseModel):
    answer: str


# ── BF-1: AIRequest is now consumed by InferenceEngine ─────────────────────


class TestBF1AIRequestConsumed(unittest.TestCase):
    """Verifies that InferenceEngine.complete_from_request() actually uses AIRequest."""

    def test_complete_from_request_renders_prompt_and_dispatches(self):
        """complete_from_request should render the template and call complete()."""
        # Use a real template so PromptBuilder succeeds.
        engine = InferenceEngine(primary_adapter=MagicMock())
        # Patch the engine's complete method to capture what would be sent.
        captured = {}

        async def fake_complete(prompt, response_schema=None, temperature=0.1, max_tokens=1024):
            captured["prompt"] = prompt
            captured["response_schema"] = response_schema
            captured["temperature"] = temperature
            captured["max_tokens"] = max_tokens
            return AIResponse(
                raw_output="ok",
                input_tokens_used=10,
                output_tokens_used=5,
                latency_ms=1.0,
            )

        engine.complete = fake_complete
        request = AIRequest(
            case_id="c-123",
            action_context="The landlord evicted the tenant without notice.",
            system_instruction="intake",  # matches templates/intake.j2
            user_query="What can I do?",
            response_schema=TestSchema,
            temperature=0.2,
            max_tokens=512,
        )

        result = asyncio.run(engine.complete_from_request(request))
        self.assertEqual(result.raw_output, "ok")
        # PromptBuilder rendered the intake template with our context.
        self.assertIn("landlord", captured["prompt"])
        self.assertIs(captured["response_schema"], TestSchema)
        self.assertEqual(captured["temperature"], 0.2)
        self.assertEqual(captured["max_tokens"], 512)

    def test_ai_request_is_exported_and_importable(self):
        from packages.ai import AIRequest as ExportedAIRequest
        self.assertIs(ExportedAIRequest, AIRequest)

    def test_all_four_templates_render_action_context_fallback(self):
        """All 4 worker templates must accept action_context via Jinja2 default()."""
        import asyncio

        class _CapturingEngine(InferenceEngine):
            def __init__(self):
                # Skip super().__init__ — we don't need real adapters.
                self.prompt_builder = PromptBuilder()
                self.captured = None

            async def complete(self, prompt, response_schema=None, temperature=0.1, max_tokens=1024):
                self.captured = prompt
                return AIResponse(
                    raw_output="ok",
                    input_tokens_used=10,
                    output_tokens_used=5,
                    latency_ms=1.0,
                )

        for template in ("intake", "planner", "synthesizer", "drafter"):
            engine = _CapturingEngine()
            request = AIRequest(
                case_id=f"c-{template}",
                action_context="UNIQUE_MARKER_FOR_TEMPLATE",
                system_instruction=template,
                user_query="citizen input",
            )
            asyncio.run(engine.complete_from_request(request))
            self.assertIn(
                "UNIQUE_MARKER_FOR_TEMPLATE",
                engine.captured,
                f"Template '{template}' did not render action_context fallback",
            )


# ── BF-2: configurable context_window ──────────────────────────────────────


class TestBF2ConfigurableContextWindow(unittest.TestCase):
    """Verifies that PromptBuilder honors a configurable context_window."""

    def test_default_context_window_is_8192(self):
        builder = PromptBuilder()
        self.assertEqual(builder.context_window, 8192)

    def test_custom_context_window_overrides_default(self):
        builder = PromptBuilder(context_window=32768)
        self.assertEqual(builder.context_window, 32768)

    def test_render_uses_builder_context_window_when_unset(self):
        """render() without context_ceiling should use self.context_window."""
        import os
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            tpl_path = os.path.join(tmp, "tiny.j2")
            with open(tpl_path, "w") as f:
                f.write("System: {{ msg }}\n")

            # 8192-window: a short prompt fits comfortably.
            builder = PromptBuilder(template_dir=tmp, context_window=8192)
            prompt = builder.render(
                template_name="tiny",
                context={"msg": "hello"},
                history=[],
                max_tokens=100,
            )
            self.assertIn("hello", prompt)

    def test_render_raises_on_overflow_against_small_window(self):
        """A 100-token context ceiling with a 100-token max_tokens leaves no room."""
        import os
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            tpl_path = os.path.join(tmp, "big.j2")
            with open(tpl_path, "w") as f:
                # ~300 chars → ~75 tokens
                f.write("System: " + "x" * 300 + "\n")

            builder = PromptBuilder(template_dir=tmp, context_window=50)
            with self.assertRaises(ContextOverflowError):
                builder.render(
                    template_name="big",
                    context={},
                    history=[],
                    max_tokens=40,  # 40 + 75 > 50
                )


# ── BF-3: BaseHTTPAdapter is the shared pipeline ───────────────────────────


class TestBF3BaseHTTPAdapter(unittest.TestCase):
    """Verifies that both concrete adapters inherit from BaseHTTPAdapter."""

    def test_llama_cpp_inherits_base(self):
        self.assertTrue(issubclass(LlamaCppAdapter, BaseHTTPAdapter))

    def test_openai_style_inherits_base(self):
        self.assertTrue(issubclass(OpenAIStyleAdapter, BaseHTTPAdapter))

    def test_base_adapter_is_abstract_via_not_implemented(self):
        """BaseHTTPAdapter should not be directly usable — hooks raise."""
        # Construct a minimal BaseHTTPAdapter subclass that does NOT
        # override the hooks, and verify the hooks raise NotImplementedError.
        class BareAdapter(BaseHTTPAdapter):
            pass

        adapter = BareAdapter(endpoint_url="http://localhost:1")
        with self.assertRaises(NotImplementedError):
            adapter._build_payload("p", None, 0.1, 100)
        with self.assertRaises(NotImplementedError):
            adapter._extract_response({}, None, "p")

    def test_subclass_only_overrides_two_hooks(self):
        """A minimal subclass with only the two hooks should produce a working adapter."""
        class MinimalAdapter(BaseHTTPAdapter):
            def _build_payload(self, prompt, response_schema, temperature, max_tokens):
                return {"prompt": prompt, "temp": temperature}

            def _extract_response(self, data, response_schema, prompt):
                return data.get("out", ""), 1, 1

        adapter = MinimalAdapter(endpoint_url="http://localhost:1")
        self.assertEqual(adapter.count_tokens("abcd"), 1)
        # Verify it's a valid AIModelAdapter
        from packages.ai.interfaces import AIModelAdapter
        self.assertIsInstance(adapter, AIModelAdapter)


# ── BF-4: Circuit breaker short-circuits on consecutive failures ───────────


class TestBF4CircuitBreaker(unittest.TestCase):
    """Verifies that the circuit breaker opens after N consecutive failures."""

    def test_circuit_starts_closed(self):
        cb = _CircuitBreaker(failure_threshold=3, cooldown_seconds=30.0)
        self.assertEqual(cb.state, "CLOSED")

    def test_circuit_opens_after_threshold_failures(self):
        cb = _CircuitBreaker(failure_threshold=3, cooldown_seconds=30.0)
        cb.on_failure()
        cb.on_failure()
        self.assertEqual(cb.state, "CLOSED")  # not yet
        cb.on_failure()
        self.assertEqual(cb.state, "OPEN")

    def test_open_circuit_raises_before_request(self):
        cb = _CircuitBreaker(failure_threshold=2, cooldown_seconds=30.0)
        cb.on_failure()
        cb.on_failure()
        self.assertEqual(cb.state, "OPEN")
        with self.assertRaises(CircuitBreakerOpenError):
            cb.before_request()

    def test_success_resets_circuit(self):
        cb = _CircuitBreaker(failure_threshold=3, cooldown_seconds=30.0)
        cb.on_failure()
        cb.on_failure()
        cb.on_success()
        self.assertEqual(cb.state, "CLOSED")
        # Should not raise
        cb.before_request()

    def test_circuit_breaker_integrates_with_adapter(self):
        """A failing adapter should open its circuit after threshold consecutive failures."""
        from unittest.mock import patch
        import requests as _requests

        adapter = LlamaCppAdapter(
            endpoint_url="http://localhost:1",  # nothing listening
            timeout_connect=0.5,
            timeout_read=0.5,
            max_retries=1,
            circuit_breaker=_CircuitBreaker(failure_threshold=2, cooldown_seconds=30.0),
        )

        # Force two consecutive failures.
        for _ in range(2):
            with self.assertRaises((AIException, InferenceTimeoutError)):
                asyncio.run(adapter.complete("test"))

        # Circuit should now be OPEN — the next call must short-circuit
        # without even attempting a network call.
        self.assertEqual(adapter.circuit_state, "OPEN")
        with self.assertRaises(CircuitBreakerOpenError):
            asyncio.run(adapter.complete("test"))


# ── PromptBuilder is now in the public API ──────────────────────────────────


class TestPromptBuilderExported(unittest.TestCase):
    def test_prompt_builder_importable_from_package(self):
        from packages.ai import PromptBuilder as ExportedPB
        self.assertIs(ExportedPB, PromptBuilder)

    def test_count_tokens_importable_from_package(self):
        from packages.ai import count_tokens as ExportedCT
        self.assertIs(ExportedCT, count_tokens)


if __name__ == "__main__":
    unittest.main()
