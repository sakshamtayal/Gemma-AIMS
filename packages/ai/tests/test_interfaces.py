import ast
import inspect
import unittest
from abc import ABC
from pathlib import Path
from typing import Optional
from pydantic import BaseModel, ValidationError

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


class TestExceptions(unittest.TestCase):
    """Verifies that all defined AI exceptions exist and follow the proper hierarchy."""

    def test_exception_hierarchy(self):
        self.assertTrue(issubclass(AIException, Exception))
        self.assertTrue(issubclass(ConfigurationError, AIException))
        self.assertTrue(issubclass(InferenceTimeoutError, AIException))
        self.assertTrue(issubclass(ContextOverflowError, AIException))
        self.assertTrue(issubclass(ResponseParsingError, AIException))
        self.assertTrue(issubclass(BackendFallbackExhaustedError, AIException))

    def test_exception_raising(self):
        with self.assertRaises(AIException):
            raise ConfigurationError("test config error")

        with self.assertRaises(AIException):
            raise InferenceTimeoutError("test timeout")

        with self.assertRaises(AIException):
            raise ContextOverflowError("test overflow")

        with self.assertRaises(AIException):
            raise ResponseParsingError("test parsing error")

        with self.assertRaises(AIException):
            raise BackendFallbackExhaustedError("test fallbacks exhausted")


class TestAIRequestSchema(unittest.TestCase):
    """Verifies AIRequest validation, defaults, constraints, and arbitrary type allowance."""

    def test_valid_request_minimal(self):
        req = AIRequest(
            case_id="case-123",
            action_context="User is checking intake forms.",
            system_instruction="intake",
        )
        self.assertEqual(req.case_id, "case-123")
        self.assertEqual(req.action_context, "User is checking intake forms.")
        self.assertEqual(req.system_instruction, "intake")
        self.assertIsNone(req.user_query)
        self.assertIsNone(req.response_schema)
        self.assertEqual(req.temperature, 0.1)
        self.assertEqual(req.max_tokens, 1024)

    def test_valid_request_full(self):
        class DummySchema(BaseModel):
            decision: str
            confidence: float

        req = AIRequest(
            case_id="case-456",
            action_context="Fact synthesis stage.",
            system_instruction="synthesizer",
            user_query="Can you extract the name?",
            response_schema=DummySchema,
            temperature=0.7,
            max_tokens=256,
        )
        self.assertEqual(req.case_id, "case-456")
        self.assertEqual(req.action_context, "Fact synthesis stage.")
        self.assertEqual(req.system_instruction, "synthesizer")
        self.assertEqual(req.user_query, "Can you extract the name?")
        self.assertEqual(req.response_schema, DummySchema)
        self.assertEqual(req.temperature, 0.7)
        self.assertEqual(req.max_tokens, 256)

    def test_temperature_validation(self):
        # Temperature below 0.0
        with self.assertRaises(ValidationError):
            AIRequest(
                case_id="case-1",
                action_context="ctx",
                system_instruction="inst",
                temperature=-0.1,
            )
        # Temperature above 1.0
        with self.assertRaises(ValidationError):
            AIRequest(
                case_id="case-1",
                action_context="ctx",
                system_instruction="inst",
                temperature=1.1,
            )

    def test_max_tokens_validation(self):
        # max_tokens less than 1
        with self.assertRaises(ValidationError):
            AIRequest(
                case_id="case-1",
                action_context="ctx",
                system_instruction="inst",
                max_tokens=0,
            )


class TestAIResponseSchema(unittest.TestCase):
    """Verifies AIResponse validation, defaults, and parsing."""

    def test_valid_response(self):
        res = AIResponse(
            raw_output="Selected path: intake.",
            parsed_proposal={"action": "proceed"},
            input_tokens_used=120,
            output_tokens_used=45,
            matched_schema_name="ActionProposal",
            latency_ms=350.5,
        )
        self.assertEqual(res.raw_output, "Selected path: intake.")
        self.assertEqual(res.parsed_proposal, {"action": "proceed"})
        self.assertEqual(res.input_tokens_used, 120)
        self.assertEqual(res.output_tokens_used, 45)
        self.assertEqual(res.matched_schema_name, "ActionProposal")
        self.assertEqual(res.latency_ms, 350.5)


class TestAIModelAdapter(unittest.TestCase):
    """Verifies that AIModelAdapter is an ABC and enforces complete and count_tokens methods."""

    def test_cannot_instantiate_base_class(self):
        with self.assertRaises(TypeError):
            AIModelAdapter()

    def test_concrete_implementation(self):
        class DummyAdapter(AIModelAdapter):
            async def complete(
                self,
                prompt: str,
                response_schema: Optional[type[BaseModel]] = None,
                temperature: float = 0.1,
                max_tokens: int = 1024,
            ) -> AIResponse:
                return AIResponse(
                    raw_output="test completion",
                    input_tokens_used=5,
                    output_tokens_used=5,
                    latency_ms=10.0,
                )

            def count_tokens(self, text: str) -> int:
                return len(text) // 4

        adapter = DummyAdapter()
        self.assertEqual(adapter.count_tokens("hello world"), 2)

        # Check async complete signature and existence
        self.assertTrue(inspect.iscoroutinefunction(adapter.complete))


class TestAIPackageBoundaries(unittest.TestCase):
    """Verifies dependency rules for the AI reasoning package.

    Assures that packages/ai does not import from packages.database, packages.api,
    or other forbidden components.
    """

    def test_ai_depends_only_on_domain_and_stdlib_and_allowed_libs(self):
        ai_root = Path(__file__).resolve().parents[1]
        stdlib_modules = {
            "abc", "ast", "asyncio", "base64", "collections", "contextlib",
            "copy", "dataclasses", "datetime", "enum", "functools", "hashlib",
            "inspect", "io", "itertools", "json", "logging", "os", "pathlib", "re",
            "sqlite3", "struct", "subprocess", "sys", "tempfile", "threading", "time",
            "tomllib", "types", "typing", "typing_extensions", "unittest", "uuid", "warnings", "zoneinfo",
        }
        allowed_frameworks = {
            "pydantic", "tenacity", "jinja2", "requests", "packages.domain", "packages.ai"
        }

        violations = []
        for path in ai_root.glob("**/*.py"):
            # skip tests or cache
            if "tests" in path.parts or "__pycache__" in path.parts:
                continue
            
            source = path.read_text(encoding="utf-8")
            tree = ast.parse(source, filename=str(path))

            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        root = alias.name.split(".")[0]
                        if root not in stdlib_modules and alias.name not in allowed_frameworks:
                            if not alias.name.startswith("packages.domain") and not alias.name.startswith("packages.ai"):
                                violations.append(f"{path.name}: import {alias.name}")
                elif isinstance(node, ast.ImportFrom):
                    if node.module is None:
                        continue
                    root = node.module.split(".")[0]
                    if root not in stdlib_modules and node.module not in allowed_frameworks:
                        if not node.module.startswith("packages.domain") and not node.module.startswith("packages.ai"):
                            violations.append(f"{path.name}: from {node.module}")

        self.assertEqual(
            [], violations,
            "AI package boundary violated:\n" + "\n".join(violations)
        )
