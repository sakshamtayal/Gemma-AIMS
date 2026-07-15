# Analysis Report: Milestone 3 Design (Tool Registry and Protocol Base)

## Executive Summary
This report presents the research and design for Milestone 3 of `packages/workflow`. The objective of this milestone is to establish a robust `Tool` protocol, `ToolResult` class, and a thread-safe/async `ToolRegistry` for discovery, registration, schema validation, and safe async execution of capabilities. 

All design proposals adhere to the package architecture constraints outlined in `PROJECT.md` and `WORKFLOW_IMPLEMENTATION_PLAN.md` (no forbidden imports from `packages/api` or `packages/ui`, and delegation of active AI planning and citation checks).

---

## 1. Design of `ToolResult`
The `ToolResult` class represents the normalized outcome of a tool execution. It is defined inside `packages/workflow/tool_registry.py`.

```python
from typing import Optional

class ToolResult:
    """The normalized outcome of executing a deterministic tool capability."""
    
    def __init__(
        self, 
        tool_name: str, 
        success: bool, 
        output: str, 
        error_message: Optional[str] = None
    ) -> None:
        self.tool_name = tool_name
        self.success = success
        self.output = output
        self.error_message = error_message

    def __repr__(self) -> str:
        return (
            f"ToolResult(tool_name={self.tool_name!r}, success={self.success!r}, "
            f"output={self.output!r}, error_message={self.error_message!r})"
        )
```

---

## 2. Design of `Tool` Protocol and Base Class
To allow structural typing and simple runtime validation, we design the `Tool` interface as a runtime-checkable Protocol in `packages/workflow/tools/base.py`. We also define a `BaseTool` class that tool implementations can inherit from to obtain baseline structures.

To avoid a circular dependency at static analysis time, `ToolResult` is imported inside an `if TYPE_CHECKING` block, and the return type is annotated using a forward reference `"ToolResult"`.

```python
from typing import Protocol, runtime_checkable, Dict, Any, TYPE_CHECKING
from packages.domain import Case

if TYPE_CHECKING:
    from packages.workflow.tool_registry import ToolResult


@runtime_checkable
class Tool(Protocol):
    """Runtime checkable Protocol defining the structural contract for all workflow tools."""
    name: str
    description: str
    parameters: dict
    requires_shieldai: bool
    is_readonly: bool
    timeout_s: float

    async def execute(self, params: Dict[str, Any], case: Case) -> "ToolResult":
        """Executes a tool's capability with provided parameters on a Case aggregate root."""
        ...


class BaseTool:
    """Convenience base class that tools can inherit from to satisfy structural requirements."""
    name: str
    description: str
    parameters: dict
    requires_shieldai: bool = False
    is_readonly: bool = True
    timeout_s: float = 30.0

    async def execute(self, params: Dict[str, Any], case: Case) -> "ToolResult":
        raise NotImplementedError("Subclasses of BaseTool must implement execute.")
```

---

## 3. Design of `ToolRegistry`
The `ToolRegistry` resides in `packages/workflow/tool_registry.py`. It holds the mapping of registered tools, validates parameters before execution, manages tool execution timeouts, and wraps exceptions appropriately.

### A. Registry Protocol Check
In the `register()` method, checking `isinstance(tool, Tool)` on a `@runtime_checkable` protocol only verifies that all callables/methods (e.g. `execute`) are present. It does not check if instance attributes (like `name`, `description`, etc.) exist. Therefore, we implement a defensive registration validation checking both `isinstance` and explicit attribute existence.

### B. Parameter Validation Strategies
We analyzed two main approaches for dynamic parameter schema validation:

#### Approach 1: JSON Schema Validation (`jsonschema`)
- **How it works:** Directly validates `params` against `tool.parameters` using `jsonschema.validate()`.
- **Pros:** Native support for standard JSON Schema formats (which tools define to communicate parameters to LLMs), simple implementation, zero boilerplate.
- **Cons:** Does not automatically coerce types or inject defaults into the `params` dictionary unless utilizing a custom draft validator.

#### Approach 2: Dynamic Pydantic V2 Model (`pydantic.create_model`)
- **How it works:** Maps JSON schema property types (`string`, `integer`, `boolean`, etc.) to Python types (`str`, `int`, `bool`, etc.), and programmatically builds a Pydantic model at runtime using `create_model()`.
- **Pros:** Strong integration with Pydantic V2 (matching the rest of NyayaBot), automatic type coercion (e.g., converting `"10"` to `10` for an integer field), and automatic injection of default values.
- **Cons:** Adds complexity to map nested objects or array constraints correctly.

#### Recommended Implementation
We design the validator to support a dynamic Pydantic V2 builder. If the schema is a standard JSON schema, we construct a corresponding Pydantic Model to perform validation, raising a clean `ToolParameterError` on failure.

### Complete `ToolRegistry` implementation design:

```python
import asyncio
from typing import Dict, Any, Optional
import jsonschema
from pydantic import create_model, Field, ValidationError

from packages.domain import Case
from packages.workflow.errors import (
    ToolRegistrationError,
    ToolNotFoundError,
    ToolParameterError,
    ToolExecutionError,
    ToolTimeoutError,
)
from packages.workflow.tools.base import Tool


class ToolResult:
    """The normalized outcome of executing a deterministic tool capability."""
    def __init__(
        self, 
        tool_name: str, 
        success: bool, 
        output: str, 
        error_message: Optional[str] = None
    ) -> None:
        self.tool_name = tool_name
        self.success = success
        self.output = output
        self.error_message = error_message


def _create_pydantic_model_from_schema(schema: Dict[str, Any], model_name: str = "DynamicToolModel") -> type:
    """Helper to dynamically generate a Pydantic V2 Model from a JSON Schema dictionary."""
    type_mapping = {
        "string": str,
        "integer": int,
        "number": float,
        "boolean": bool,
        "array": list,
        "object": dict
    }
    
    properties = schema.get("properties", {})
    required = schema.get("required", [])
    
    fields = {}
    for prop_name, prop_info in properties.items():
        json_type = prop_info.get("type", "string")
        python_type = type_mapping.get(json_type, Any)
        
        default_val = prop_info.get("default")
        description = prop_info.get("description", "")
        
        if prop_name in required:
            fields[prop_name] = (python_type, Field(..., description=description))
        else:
            fields[prop_name] = (Optional[python_type], Field(default=default_val, description=description))
            
    return create_model(model_name, **fields)


class ToolRegistry:
    """Registry broker responsible for registration, validation, and safe async execution of tools."""

    def __init__(self) -> None:
        self._tools: Dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        """Registers a tool implementing the Tool protocol.
        
        Raises ToolRegistrationError if name is already registered or the tool 
        does not conform to the required protocol.
        """
        # 1. Check for duplicates
        if not hasattr(tool, "name") or not isinstance(tool.name, str):
            raise ToolRegistrationError("Tool must have a valid string 'name' attribute.")
            
        if tool.name in self._tools:
            raise ToolRegistrationError(f"Tool with name '{tool.name}' is already registered.")

        # 2. Defensively check protocol attributes and method existence
        required_attrs = {
            "name": str,
            "description": str,
            "parameters": dict,
            "requires_shieldai": bool,
            "is_readonly": bool,
            "timeout_s": (int, float)
        }
        
        missing_or_invalid = []
        for attr, expected_type in required_attrs.items():
            if not hasattr(tool, attr):
                missing_or_invalid.append(f"missing '{attr}'")
            else:
                val = getattr(tool, attr)
                if not isinstance(val, expected_type):
                    missing_or_invalid.append(f"'{attr}' has type {type(val).__name__}, expected {expected_type}")

        if not hasattr(tool, "execute") or not callable(tool.execute):
            missing_or_invalid.append("missing executable method 'execute'")

        # 3. Protocol conformance check
        if missing_or_invalid or not isinstance(tool, Tool):
            raise ToolRegistrationError(
                f"Tool '{tool.__class__.__name__}' does not conform to the Tool protocol. "
                f"Errors: {', '.join(missing_or_invalid)}"
            )

        self._tools[tool.name] = tool

    def get(self, name: str) -> Optional[Tool]:
        """Looks up a tool by its name. Returns None if not found."""
        return self._tools.get(name)

    async def validate_and_execute(self, name: str, params: Dict[str, Any], case: Case) -> ToolResult:
        """Validates parameter inputs and executes the tool asynchronously.
        
        Enforces execution timeouts and error isolation.
        
        Raises:
            ToolNotFoundError: If the tool is not registered.
            ToolParameterError: If schema validation of params fails.
            ToolTimeoutError: If execution exceeds tool.timeout_s.
            ToolExecutionError: For other execution failures.
        """
        tool = self.get(name)
        if not tool:
            raise ToolNotFoundError(f"Tool '{name}' is not registered in the registry.")

        # 1. Parameter Validation (Dynamic Pydantic compilation)
        try:
            dynamic_model = _create_pydantic_model_from_schema(tool.parameters, model_name=f"{name}_Params")
            # This triggers validation and type coercion
            validated_model = dynamic_model(**params)
            validated_params = validated_model.model_dump()
        except ValidationError as e:
            raise ToolParameterError(
                f"Parameter validation failed for tool '{name}': {str(e)}"
            ) from e
        except Exception as e:
            raise ToolParameterError(
                f"Unexpected error constructing parameter validation schema for tool '{name}': {str(e)}"
            ) from e

        # 2. Async Execution with Timeout Handling
        timeout = tool.timeout_s if tool.timeout_s > 0 else 30.0
        try:
            result = await asyncio.wait_for(
                tool.execute(validated_params, case),
                timeout=timeout
            )
            return result
        except asyncio.TimeoutError as e:
            raise ToolTimeoutError(
                f"Tool '{name}' execution timed out after {timeout} seconds."
            ) from e
        except Exception as e:
            # Let existing ToolError hierarchy propagate
            from packages.workflow.errors import ToolError
            if isinstance(e, ToolError):
                raise
            raise ToolExecutionError(
                f"Tool '{name}' raised an unhandled exception: {str(e)}"
            ) from e
```

---

## 4. Design of Unit Tests
The unit test suite will be implemented in `packages/workflow/tests/test_tool_registry.py` using `unittest.IsolatedAsyncioTestCase` to natively handle async tool executions.

### Test Structure
```python
import unittest
import asyncio
from typing import Dict, Any

from packages.domain import Case
from packages.domain.value_objects import Jurisdiction, RetentionState
from packages.workflow.errors import (
    ToolRegistrationError,
    ToolNotFoundError,
    ToolParameterError,
    ToolTimeoutError,
    ToolExecutionError,
)
from packages.workflow.tool_registry import ToolResult, ToolRegistry
from packages.workflow.tools.base import BaseTool, Tool


# Test Stub 1: Conforming Tool
class DummySearchTool:
    def __init__(self) -> None:
        self.name = "search_test"
        self.description = "Dummy statutory search tool"
        self.parameters = {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "limit": {"type": "integer", "default": 5}
            },
            "required": ["query"]
        }
        self.requires_shieldai = False
        self.is_readonly = True
        self.timeout_s = 1.0

    async def execute(self, params: Dict[str, Any], case: Case) -> ToolResult:
        query = params["query"]
        limit = params.get("limit", 5)
        return ToolResult(
            tool_name=self.name,
            success=True,
            output=f"Results for '{query}' with limit {limit}"
        )


# Test Stub 2: Slow Tool for Timeouts
class SlowDummyTool(BaseTool):
    def __init__(self) -> None:
        self.name = "slow_test"
        self.description = "Tool that sleeps to simulate latency"
        self.parameters = {"type": "object", "properties": {}}
        self.requires_shieldai = False
        self.is_readonly = True
        self.timeout_s = 0.05  # Short timeout

    async def execute(self, params: Dict[str, Any], case: Case) -> ToolResult:
        await asyncio.sleep(0.2)
        return ToolResult(tool_name=self.name, success=True, output="Finished")


# Test Stub 3: Broken Tool for Exceptions
class BrokenDummyTool(BaseTool):
    def __init__(self) -> None:
        self.name = "broken_test"
        self.description = "Tool that raises unhandled errors"
        self.parameters = {"type": "object", "properties": {}}
        self.requires_shieldai = False
        self.is_readonly = True
        self.timeout_s = 1.0

    async def execute(self, params: Dict[str, Any], case: Case) -> ToolResult:
        raise RuntimeError("Low-level database crash")


# Test Stub 4: Non-compliant Tool
class InvalidDummyTool:
    def __init__(self) -> None:
        self.name = "invalid_test"
        # Missing required protocol attributes to trigger registration failure


class TestToolRegistry(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.registry = ToolRegistry()
        self.case = Case(
            id="case-abc",
            owner="user-alpha",
            jurisdiction=Jurisdiction.IN_DL,
            language="en",
            retention_state=RetentionState.STANDARD_3YR
        )

    def test_registration_success(self) -> None:
        tool = DummySearchTool()
        self.registry.register(tool)
        self.assertIs(self.registry.get("search_test"), tool)

    def test_duplicate_registration_fails(self) -> None:
        tool1 = DummySearchTool()
        tool2 = DummySearchTool()
        self.registry.register(tool1)
        with self.assertRaises(ToolRegistrationError):
            self.registry.register(tool2)

    def test_non_compliant_registration_fails(self) -> None:
        tool = InvalidDummyTool()
        with self.assertRaises(ToolRegistrationError):
            self.registry.register(tool)

    async def test_validate_and_execute_happy_path(self) -> None:
        tool = DummySearchTool()
        self.registry.register(tool)
        
        # Verify valid validation and parameter passing
        res = await self.registry.validate_and_execute(
            name="search_test",
            params={"query": "RTI act", "limit": 10},
            case=self.case
        )
        self.assertTrue(res.success)
        self.assertEqual(res.tool_name, "search_test")
        self.assertEqual(res.output, "Results for 'RTI act' with limit 10")
        self.assertIsNone(res.error_message)

    async def test_validate_and_execute_missing_required_param(self) -> None:
        tool = DummySearchTool()
        self.registry.register(tool)
        
        # Missing the required 'query' parameter
        with self.assertRaises(ToolParameterError):
            await self.registry.validate_and_execute(
                name="search_test",
                params={"limit": 5},
                case=self.case
            )

    async def test_validate_and_execute_invalid_param_type(self) -> None:
        tool = DummySearchTool()
        self.registry.register(tool)
        
        # limit is expected to be integer
        with self.assertRaises(ToolParameterError):
            await self.registry.validate_and_execute(
                name="search_test",
                params={"query": "RTI act", "limit": "high"},
                case=self.case
            )

    async def test_validate_and_execute_not_found(self) -> None:
        with self.assertRaises(ToolNotFoundError):
            await self.registry.validate_and_execute(
                name="unknown_tool",
                params={},
                case=self.case
            )

    async def test_validate_and_execute_timeout_handling(self) -> None:
        tool = SlowDummyTool()
        self.registry.register(tool)
        
        with self.assertRaises(ToolTimeoutError):
            await self.registry.validate_and_execute(
                name="slow_test",
                params={},
                case=self.case
            )

    async def test_validate_and_execute_exception_handling(self) -> None:
        tool = BrokenDummyTool()
        self.registry.register(tool)
        
        with self.assertRaises(ToolExecutionError):
            await self.registry.validate_and_execute(
                name="broken_test",
                params={},
                case=self.case
            )
```
