import unittest
import math
from pydantic import BaseModel, ValidationError
from pydantic_core import PydanticSerializationError
from packages.ai.interfaces import AIRequest, AIResponse


class StressDummySchema(BaseModel):
    decision: str
    confidence: float


class TestAIRequestStress(unittest.TestCase):
    """Stress tests and validation edge-cases for AIRequest."""

    def test_serialization_success_with_response_schema(self):
        """Verify that AIRequest with a class/type object in response_schema serializes successfully to JSON and validates back."""
        req = AIRequest(
            case_id="case-123",
            action_context="Context",
            system_instruction="sys-inst",
            response_schema=StressDummySchema,
        )
        
        # Test model_dump()
        try:
            dumped = req.model_dump()
            # If it succeeds, verify if response_schema is preserved or serialized
            self.assertEqual(dumped["response_schema"], StressDummySchema)
            
            # Verify we can load it back from the dumped dict
            req_loaded = AIRequest.model_validate(dumped)
            self.assertEqual(req_loaded.response_schema, StressDummySchema)
        except Exception as e:
            self.fail(f"model_dump or model_validate from dict failed: {e}")

        # Test model_dump_json()
        # Since StressDummySchema is a class object, it should serialize to "StressDummySchema" in JSON.
        json_str = req.model_dump_json()
        self.assertIn('"response_schema":"StressDummySchema"', json_str)

        # Verify roundtrip deserialization from JSON string
        req_loaded_json = AIRequest.model_validate_json(json_str)
        self.assertEqual(req_loaded_json.response_schema, StressDummySchema)

    def test_serialization_success_without_response_schema(self):
        """Verify that AIRequest serializes successfully when response_schema is None."""
        req = AIRequest(
            case_id="case-123",
            action_context="Context",
            system_instruction="sys-inst",
            response_schema=None,
        )
        json_str = req.model_dump_json()
        self.assertIn("case-123", json_str)
        self.assertIn("null", json_str) # response_schema should be serialized as null

    def test_empty_strings(self):
        """Test if empty strings raise ValidationError for required fields."""
        # AIRequest requires case_id, action_context, and system_instruction to be non-empty.
        with self.assertRaises(ValidationError):
            AIRequest(
                case_id="",
                action_context="valid_context",
                system_instruction="valid_instruction",
            )
        with self.assertRaises(ValidationError):
            AIRequest(
                case_id="valid_id",
                action_context="",
                system_instruction="valid_instruction",
            )
        with self.assertRaises(ValidationError):
            AIRequest(
                case_id="valid_id",
                action_context="valid_context",
                system_instruction="",
            )

    def test_large_input_strings(self):
        """Test with very large strings to check for memory exhaustion or performance issues."""
        large_str = "A" * (10 * 1024 * 1024) # 10 MB string
        req = AIRequest(
            case_id=large_str,
            action_context=large_str,
            system_instruction="instruction",
            user_query=large_str,
        )
        self.assertEqual(len(req.case_id), 10 * 1024 * 1024)

    def test_temperature_extremes(self):
        """Test boundary conditions for temperature."""
        # 0.0 and 1.0 are valid boundary conditions
        req1 = AIRequest(case_id="1", action_context="ctx", system_instruction="ins", temperature=0.0)
        self.assertEqual(req1.temperature, 0.0)
        
        req2 = AIRequest(case_id="1", action_context="ctx", system_instruction="ins", temperature=1.0)
        self.assertEqual(req2.temperature, 1.0)

        # Invalid temperature: NaN, Inf
        with self.assertRaises(ValidationError):
            AIRequest(case_id="1", action_context="ctx", system_instruction="ins", temperature=float('nan'))
        
        with self.assertRaises(ValidationError):
            AIRequest(case_id="1", action_context="ctx", system_instruction="ins", temperature=float('inf'))

        with self.assertRaises(ValidationError):
            AIRequest(case_id="1", action_context="ctx", system_instruction="ins", temperature=float('-inf'))

    def test_max_tokens_extremes(self):
        """Test boundary conditions for max_tokens."""
        # 1 is the minimum valid max_tokens
        req = AIRequest(case_id="1", action_context="ctx", system_instruction="ins", max_tokens=1)
        self.assertEqual(req.max_tokens, 1)

        # Invalid max_tokens: 0 or negative
        with self.assertRaises(ValidationError):
            AIRequest(case_id="1", action_context="ctx", system_instruction="ins", max_tokens=0)
        
        with self.assertRaises(ValidationError):
            AIRequest(case_id="1", action_context="ctx", system_instruction="ins", max_tokens=-100)

        # Non-integer value validation (Pydantic might coerce float to int or raise error)
        # In Pydantic V2, parsing a float to int when using strict mode is disallowed, but in lax mode it might coerce.
        # Let's see what happens with a float.
        try:
            req_float = AIRequest(case_id="1", action_context="ctx", system_instruction="ins", max_tokens=10.5)
            # If it coerced, it must be either 10 or raise ValidationError
            self.assertIn(req_float.max_tokens, (10, 11))
        except ValidationError:
            # Raising ValidationError is also valid and expected in strict contexts
            pass

    def test_response_schema_validation(self):
        """Test how AIRequest handles non-BaseModel types or instances passed to response_schema."""
        # 1. Standard python class that is not a BaseModel
        class StandardClass:
            pass

        with self.assertRaises(ValidationError):
            AIRequest(
                case_id="1",
                action_context="ctx",
                system_instruction="ins",
                response_schema=StandardClass,
            )

        # 2. A built-in type like int
        with self.assertRaises(ValidationError):
            AIRequest(
                case_id="1",
                action_context="ctx",
                system_instruction="ins",
                response_schema=int,
            )

        # 3. An instance of BaseModel instead of a type/class itself
        instance = StressDummySchema(decision="approve", confidence=0.9)
        with self.assertRaises(ValidationError):
            AIRequest(
                case_id="1",
                action_context="ctx",
                system_instruction="ins",
                response_schema=instance,
            )

        # 4. A dictionary representing a schema or a dict
        with self.assertRaises(ValidationError):
            AIRequest(
                case_id="1",
                action_context="ctx",
                system_instruction="ins",
                response_schema={"type": "object"},
            )


class TestAIResponseStress(unittest.TestCase):
    """Stress tests and validation edge-cases for AIResponse."""

    def test_invalid_negative_tokens_and_latency(self):
        """Check if negative token counts and negative latencies raise validation errors."""
        with self.assertRaises(ValidationError):
            AIResponse(
                raw_output="raw",
                input_tokens_used=-10,
                output_tokens_used=5,
                latency_ms=10.0,
            )
        with self.assertRaises(ValidationError):
            AIResponse(
                raw_output="raw",
                input_tokens_used=10,
                output_tokens_used=-5,
                latency_ms=10.0,
            )
        with self.assertRaises(ValidationError):
            AIResponse(
                raw_output="raw",
                input_tokens_used=10,
                output_tokens_used=5,
                latency_ms=-100.0,
            )

    def test_latency_nan_and_inf(self):
        """Check if NaN and Inf latencies raise validation errors."""
        with self.assertRaises(ValidationError):
            AIResponse(
                raw_output="raw",
                input_tokens_used=10,
                output_tokens_used=5,
                latency_ms=float('nan'),
            )

        with self.assertRaises(ValidationError):
            AIResponse(
                raw_output="raw",
                input_tokens_used=10,
                output_tokens_used=5,
                latency_ms=float('inf'),
            )

    def test_parsing_malformed_json_proposal(self):
        """Verify behavior with complex or deeply nested dict in parsed_proposal."""
        nested_dict = {}
        curr = nested_dict
        for i in range(1000): # 1000 levels deep
            curr["child"] = {}
            curr = curr["child"]
        
        res = AIResponse(
            raw_output="raw",
            parsed_proposal=nested_dict,
            input_tokens_used=10,
            output_tokens_used=5,
            latency_ms=12.5,
        )
        self.assertEqual(res.parsed_proposal, nested_dict)


class TestPerformanceStress(unittest.TestCase):
    """Measures performance and resource behavior under high load."""

    def test_bulk_creation_performance(self):
        """Create 10,000 instances of AIRequest and AIResponse to measure execution time."""
        import time
        
        start_time = time.time()
        for i in range(10000):
            AIRequest(
                case_id=f"case-{i}",
                action_context="Context standard line info",
                system_instruction="system-instruction-template-name",
                temperature=0.2,
                max_tokens=500,
            )
        duration = time.time() - start_time
        # We expect 10,000 instantiations to take less than 1.0 second on modern CPUs
        print(f"\n[Performance] Time to create 10,000 AIRequests: {duration:.4f} seconds")
        self.assertLess(duration, 3.0)

        start_time = time.time()
        for i in range(10000):
            AIResponse(
                raw_output="Reasoning done.",
                parsed_proposal={"status": "ok", "index": i},
                input_tokens_used=100,
                output_tokens_used=50,
                matched_schema_name="StandardSchema",
                latency_ms=45.2,
            )
        duration = time.time() - start_time
        print(f"[Performance] Time to create 10,000 AIResponses: {duration:.4f} seconds")
        self.assertLess(duration, 3.0)
