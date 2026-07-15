import unittest
import asyncio
from typing import Dict, Any, Optional, Type
from pydantic import BaseModel, Field

from packages.domain import Case, Jurisdiction, RetentionState
from packages.workflow.tool_registry import ToolResult, ToolRegistry
from packages.workflow.tools.base import Tool, BaseTool
from packages.workflow.errors import (
    ToolRegistrationError,
    ToolNotFoundError,
    ToolParameterError,
    ToolExecutionError,
    ToolTimeoutError
)


class MockPydanticParams(BaseModel):
    """Pydantic model for testing tool parameters."""
    query: str = Field(..., description="The search query")
    limit: int = Field(default=10, ge=1)


class MockTool:
    """A helper mock class that implements the Tool protocol."""

    def __init__(
        self,
        name: str = "mock_tool",
        description: str = "A mock tool for testing",
        parameters: Optional[Any] = None,
        requires_shieldai: bool = False,
        is_readonly: bool = True,
        timeout_s: float = 1.0,
        execute_fn: Optional[Any] = None
    ) -> None:
        self.name = name
        self.description = description
        self.parameters = parameters if parameters is not None else {"type": "object", "properties": {}}
        self.requires_shieldai = requires_shieldai
        self.is_readonly = is_readonly
        self.timeout_s = timeout_s
        self.execute_fn = execute_fn

    async def execute(self, params: Dict[str, Any], case: Case) -> ToolResult:
        if self.execute_fn:
            return await self.execute_fn(params, case)
        return ToolResult(tool_name=self.name, success=True, output="success")


class TestToolRegistry(unittest.IsolatedAsyncioTestCase):
    """Unit test suite for the ToolRegistry, Tool, and ToolResult."""

    def setUp(self) -> None:
        self.registry = ToolRegistry()
        self.case = Case(
            id="case-123",
            owner="user-123",
            jurisdiction=Jurisdiction.IN,
            language="en",
            retention_state=RetentionState.PERMANENT
        )

    def test_tool_result_repr(self) -> None:
        """Test ToolResult's string representation."""
        res = ToolResult(tool_name="test_tool", success=True, output="output data", error_message=None)
        self.assertIn("test_tool", repr(res))
        self.assertIn("success=True", repr(res))

    def test_register_success(self) -> None:
        """Verify successful registration of a valid tool."""
        tool = MockTool(name="test_tool")
        self.registry.register(tool)
        self.assertEqual(self.registry.get("test_tool"), tool)

    def test_register_duplicate_raises_error(self) -> None:
        """Verify duplicate checks during registration."""
        tool1 = MockTool(name="test_tool")
        tool2 = MockTool(name="test_tool")
        self.registry.register(tool1)
        with self.assertRaises(ToolRegistrationError) as ctx:
            self.registry.register(tool2)
        self.assertIn("already registered", str(ctx.exception))

    def test_register_invalid_protocol_raises_error(self) -> None:
        """Verify registration fails when tool does not implement Tool protocol."""
        # Case A: An arbitrary class instance with no Tool properties
        class NotATool:
            pass

        with self.assertRaises(ToolRegistrationError):
            self.registry.register(NotATool())  # type: ignore

        # Case B: Missing name
        class MissingNameTool:
            description = "desc"
            parameters = {}
            requires_shieldai = False
            is_readonly = True
            timeout_s = 5.0
            async def execute(self, params: Dict[str, Any], case: Case) -> ToolResult:
                return ToolResult("test", True, "")

        with self.assertRaises(ToolRegistrationError):
            self.registry.register(MissingNameTool())  # type: ignore

        # Case C: Non-callable execute
        class NonCallableExecuteTool:
            name = "bad_tool"
            description = "desc"
            parameters = {}
            requires_shieldai = False
            is_readonly = True
            timeout_s = 5.0
            execute = "not a function"

        with self.assertRaises(ToolRegistrationError):
            self.registry.register(NonCallableExecuteTool())  # type: ignore

    def test_get_non_existent_tool(self) -> None:
        """Verify get returns None for unregistered tools."""
        self.assertIsNone(self.registry.get("non_existent"))

    async def test_validate_and_execute_not_found(self) -> None:
        """Verify execution of unregistered tool raises ToolNotFoundError."""
        with self.assertRaises(ToolNotFoundError) as ctx:
            await self.registry.validate_and_execute("unknown_tool", {}, self.case)
        self.assertIn("not found in registry", str(ctx.exception))

    async def test_validate_and_execute_json_schema_happy_path(self) -> None:
        """Verify JSON Schema parameter validation with valid inputs."""
        json_schema = {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "limit": {"type": "integer", "default": 10}
            },
            "required": ["query"]
        }
        tool = MockTool(name="search_laws", parameters=json_schema)
        self.registry.register(tool)

        # Happy path execution
        result = await self.registry.validate_and_execute("search_laws", {"query": "RTI ACT"}, self.case)
        self.assertTrue(result.success)
        self.assertEqual(result.output, "success")

    async def test_validate_and_execute_json_schema_validation_error(self) -> None:
        """Verify JSON Schema parameter validation fails with invalid inputs."""
        json_schema = {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "limit": {"type": "integer", "default": 10}
            },
            "required": ["query"]
        }
        tool = MockTool(name="search_laws", parameters=json_schema)
        self.registry.register(tool)

        # Missing required parameter "query"
        with self.assertRaises(ToolParameterError) as ctx:
            await self.registry.validate_and_execute("search_laws", {"limit": 5}, self.case)
        self.assertIn("validation failed", str(ctx.exception).lower())

        # Invalid type for "limit" (should be integer)
        with self.assertRaises(ToolParameterError) as ctx:
            await self.registry.validate_and_execute("search_laws", {"query": "RTI ACT", "limit": "not-an-int"}, self.case)
        self.assertIn("validation failed", str(ctx.exception).lower())

    async def test_validate_and_execute_pydantic_happy_path(self) -> None:
        """Verify validation with Pydantic model parameters with valid inputs."""
        tool = MockTool(name="pydantic_tool", parameters=MockPydanticParams)
        self.registry.register(tool)

        # Happy path
        result = await self.registry.validate_and_execute("pydantic_tool", {"query": "CPC Section 9", "limit": 5}, self.case)
        self.assertTrue(result.success)

    async def test_validate_and_execute_pydantic_validation_error(self) -> None:
        """Verify validation with Pydantic model parameters fails with invalid inputs."""
        tool = MockTool(name="pydantic_tool", parameters=MockPydanticParams)
        self.registry.register(tool)

        # Missing query
        with self.assertRaises(ToolParameterError) as ctx:
            await self.registry.validate_and_execute("pydantic_tool", {"limit": 5}, self.case)
        self.assertIn("validation failed", str(ctx.exception).lower())

        # Invalid limit (less than 1)
        with self.assertRaises(ToolParameterError) as ctx:
            await self.registry.validate_and_execute("pydantic_tool", {"query": "test", "limit": 0}, self.case)
        self.assertIn("validation failed", str(ctx.exception).lower())

    async def test_validate_and_execute_timeout_raises_error(self) -> None:
        """Verify execution timeout raises ToolTimeoutError."""
        async def slow_execute(params: Dict[str, Any], case: Case) -> ToolResult:
            await asyncio.sleep(0.5)
            return ToolResult(tool_name="slow_tool", success=True, output="done")

        # Set timeout to 0.1s, execution takes 0.5s
        tool = MockTool(name="slow_tool", timeout_s=0.1, execute_fn=slow_execute)
        self.registry.register(tool)

        with self.assertRaises(ToolTimeoutError) as ctx:
            await self.registry.validate_and_execute("slow_tool", {}, self.case)
        self.assertIn("timed out after 0.1 seconds", str(ctx.exception))

    async def test_validate_and_execute_exception_handling(self) -> None:
        """Verify in-tool python exceptions are wrapped in ToolExecutionError."""
        async def buggy_execute(params: Dict[str, Any], case: Case) -> ToolResult:
            raise ValueError("Something went terribly wrong inside the tool.")

        tool = MockTool(name="buggy_tool", execute_fn=buggy_execute)
        self.registry.register(tool)

        with self.assertRaises(ToolExecutionError) as ctx:
            await self.registry.validate_and_execute("buggy_tool", {}, self.case)
        self.assertIn("ValueError", str(ctx.exception))
        self.assertIn("Something went terribly wrong", str(ctx.exception))

    def test_dynamic_pydantic_model_creation(self) -> None:
        """Test dynamic Pydantic model conversion utility from JSON Schema."""
        json_schema = {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search keyword"},
                "limit": {"type": "integer", "default": 5, "description": "Result count limit"}
            },
            "required": ["query"]
        }
        
        dynamic_model = ToolRegistry._create_dynamic_pydantic_model(json_schema)
        self.assertTrue(issubclass(dynamic_model, BaseModel))

        # Test instantiation
        inst = dynamic_model(query="test_query")
        self.assertEqual(inst.query, "test_query")
        self.assertEqual(inst.limit, 5)

        # Test validation error
        with self.assertRaises(Exception):
            dynamic_model(limit=2)
