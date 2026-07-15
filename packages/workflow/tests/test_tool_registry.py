import unittest
import asyncio
from pydantic import BaseModel, Field
from typing import Dict, Any

from packages.domain import Case
from packages.domain.value_objects import Jurisdiction, RetentionState
from packages.workflow.tool_registry import ToolRegistry, ToolResult
from packages.workflow.tools.base import BaseTool
from packages.workflow.errors import (
    ToolRegistrationError,
    ToolNotFoundError,
    ToolParameterError,
    ToolTimeoutError
)


class DummyParams(BaseModel):
    arg1: str
    arg2: int = 10


class DummyTool(BaseTool):
    name = "dummy_tool"
    description = "A test tool"
    parameters = DummyParams
    requires_shieldai = False
    is_readonly = True
    timeout_s = 1.0

    async def execute(self, params: Dict[str, Any], case: Case) -> ToolResult:
        return ToolResult(self.name, True, f"Executed: {params['arg1']} with {params['arg2']}")


class TimeoutDummyTool(BaseTool):
    name = "timeout_tool"
    description = "A timeout tool"
    parameters = {"type": "object", "properties": {}}
    requires_shieldai = False
    is_readonly = True
    timeout_s = 0.05

    async def execute(self, params: Dict[str, Any], case: Case) -> ToolResult:
        await asyncio.sleep(0.5)
        return ToolResult(self.name, True, "done")


class TestToolRegistry(unittest.TestCase):
    def setUp(self):
        self.registry = ToolRegistry()
        self.case = Case(
            id="test-case",
            owner="owner-1",
            jurisdiction=Jurisdiction.IN,
            language="en",
            retention_state=RetentionState.STANDARD_3YR
        )

    def test_register_and_get(self):
        tool = DummyTool()
        self.registry.register(tool)
        self.assertEqual(self.registry.get("dummy_tool"), tool)

    def test_register_duplicate_raises(self):
        tool1 = DummyTool()
        tool2 = DummyTool()
        self.registry.register(tool1)
        with self.assertRaises(ToolRegistrationError):
            self.registry.register(tool2)

    def test_invalid_parameters_raises(self):
        tool = DummyTool()
        self.registry.register(tool)
        # arg1 missing
        with self.assertRaises(ToolParameterError):
            asyncio.run(self.registry.validate_and_execute("dummy_tool", {"arg2": 5}, self.case))

    def test_execute_success(self):
        tool = DummyTool()
        self.registry.register(tool)
        res = asyncio.run(self.registry.validate_and_execute("dummy_tool", {"arg1": "hello", "arg2": 42}, self.case))
        self.assertTrue(res.success)
        self.assertEqual(res.output, "Executed: hello with 42")

    def test_timeout_raises(self):
        tool = TimeoutDummyTool()
        self.registry.register(tool)
        with self.assertRaises(ToolTimeoutError):
            asyncio.run(self.registry.validate_and_execute("timeout_tool", {}, self.case))

if __name__ == "__main__":
    unittest.main()
