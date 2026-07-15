"""Tests for NyayaBot AI adapters and fallback inference engine."""

import asyncio
import json
import unittest
from unittest.mock import patch, MagicMock
import requests
from pydantic import BaseModel

from packages.ai.errors import (
    InferenceTimeoutError,
    ResponseParsingError,
    BackendFallbackExhaustedError,
    AIException,
)
from packages.ai.interfaces import AIResponse
from packages.ai.adapters.gbnf import generate_gbnf
from packages.ai.adapters.llama_cpp import LlamaCppAdapter
from packages.ai.adapters.openai_style import OpenAIStyleAdapter
from packages.ai.engine import InferenceEngine


class TestSchema(BaseModel):
    name: str
    age: int


class TestGBNFGenerator(unittest.TestCase):
    """Verifies that GBNF grammar is correctly generated from Pydantic schemas."""

    def test_simple_schema_to_gbnf(self):
        gbnf = generate_gbnf(TestSchema)
        self.assertIn('root ::= "{" space "\\"name\\"" space ":" space string "," space "\\"age\\"" space ":" space number "}"', gbnf)
        self.assertIn('string ::= "\\"" [^\\"]* "\\""', gbnf)
        self.assertIn('number ::= [0-9]+ ( "." [0-9]+ )?', gbnf)


class TestLlamaCppAdapter(unittest.IsolatedAsyncioTestCase):
    """Tests LlamaCppAdapter complete behavior with mock HTTP requests."""

    @patch("requests.post")
    async def test_successful_completion(self, mock_post):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "content": '{"name": "Alice", "age": 30}',
            "timings": {"prompt_n": 10, "predicted_n": 15},
        }
        mock_post.return_value = mock_response

        adapter = LlamaCppAdapter("http://localhost:8080/completion")
        res = await adapter.complete("prompt", response_schema=TestSchema)

        self.assertIsInstance(res, AIResponse)
        self.assertEqual(res.raw_output, '{"name": "Alice", "age": 30}')
        self.assertEqual(res.parsed_proposal, {"name": "Alice", "age": 30})
        self.assertEqual(res.input_tokens_used, 10)
        self.assertEqual(res.output_tokens_used, 15)
        self.assertEqual(res.matched_schema_name, "TestSchema")

    @patch("requests.post")
    async def test_http_timeout_raises_inference_timeout(self, mock_post):
        mock_post.side_effect = requests.exceptions.Timeout("Connection timed out")

        adapter = LlamaCppAdapter("http://localhost:8080/completion")
        with self.assertRaises(InferenceTimeoutError):
            await adapter.complete("prompt")

    @patch("requests.post")
    async def test_transient_failure_retries_and_succeeds(self, mock_post):
        # First call raises ConnectionError, second succeeds
        mock_err = requests.exceptions.ConnectionError("Connection dropped")
        mock_success = MagicMock()
        mock_success.status_code = 200
        mock_success.json.return_value = {"content": "Hello"}

        mock_post.side_effect = [mock_err, mock_success]

        adapter = LlamaCppAdapter("http://localhost:8080/completion")
        res = await adapter.complete("prompt")
        self.assertEqual(res.raw_output, "Hello")
        self.assertEqual(mock_post.call_count, 2)

    @patch("requests.post")
    async def test_invalid_json_raises_parsing_error(self, mock_post):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"content": "not a json string"}
        mock_post.return_value = mock_response

        adapter = LlamaCppAdapter("http://localhost:8080/completion")
        with self.assertRaises(ResponseParsingError):
            await adapter.complete("prompt", response_schema=TestSchema)


class TestOpenAIStyleAdapter(unittest.IsolatedAsyncioTestCase):
    """Tests OpenAIStyleAdapter complete behavior with mock HTTP requests."""

    @patch("requests.post")
    async def test_successful_openai_completion(self, mock_post):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "choices": [{"message": {"content": '{"name": "Bob", "age": 25}'}}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 8},
        }
        mock_post.return_value = mock_response

        adapter = OpenAIStyleAdapter("http://localhost:11434/v1/chat/completions", "gemma:2b")
        res = await adapter.complete("prompt", response_schema=TestSchema)

        self.assertIsInstance(res, AIResponse)
        self.assertEqual(res.raw_output, '{"name": "Bob", "age": 25}')
        self.assertEqual(res.parsed_proposal, {"name": "Bob", "age": 25})
        self.assertEqual(res.input_tokens_used, 12)
        self.assertEqual(res.output_tokens_used, 8)


class TestInferenceEngine(unittest.IsolatedAsyncioTestCase):
    """Tests InferenceEngine primary/fallback failover logic."""

    async def test_engine_returns_primary_success(self):
        primary = MagicMock(spec=LlamaCppAdapter)
        primary.complete.return_value = AIResponse(
            raw_output="primary response",
            input_tokens_used=5,
            output_tokens_used=5,
            latency_ms=5.0,
        )
        fallback = MagicMock(spec=OpenAIStyleAdapter)

        engine = InferenceEngine(primary, fallback)
        res = await engine.complete("prompt")

        self.assertEqual(res.raw_output, "primary response")
        primary.complete.assert_called_once()
        fallback.complete.assert_not_called()

    async def test_engine_falls_back_on_primary_timeout(self):
        primary = MagicMock(spec=LlamaCppAdapter)
        primary.complete.side_effect = InferenceTimeoutError("Timeout on primary")

        fallback = MagicMock(spec=OpenAIStyleAdapter)
        fallback.complete.return_value = AIResponse(
            raw_output="fallback response",
            input_tokens_used=6,
            output_tokens_used=6,
            latency_ms=8.0,
        )

        engine = InferenceEngine(primary, fallback)
        res = await engine.complete("prompt")

        self.assertEqual(res.raw_output, "fallback response")
        primary.complete.assert_called_once()
        fallback.complete.assert_called_once()

    async def test_engine_raises_exhausted_error_when_both_fail(self):
        primary = MagicMock(spec=LlamaCppAdapter)
        primary.complete.side_effect = InferenceTimeoutError("Timeout on primary")

        fallback = MagicMock(spec=OpenAIStyleAdapter)
        fallback.complete.side_effect = AIException("Ollama offline")

        engine = InferenceEngine(primary, fallback)
        with self.assertRaises(BackendFallbackExhaustedError):
            await engine.complete("prompt")


if __name__ == "__main__":
    unittest.main()
