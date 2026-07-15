# Milestone 3 Analysis: Tool Registry and Protocol Base

This report presents the research and architectural design for **Milestone 3 (Tool Registry and Protocol Base)** of the `packages/workflow` package.

---

## 1. Architectural Overview & Context

`packages/workflow` is the ReAct loop orchestrator layer of NyayaBot. It is responsible for orchestrating tool calls within transactional case states. Milestone 3 establishes the foundation for discovering, validating, and executing tools via a unified interface, decoupling the orchestrator from concrete tool implementations.

### Dependency Graph (Zoomed to Milestone 3)
```
          ┌───────────────────────────────────┐
          │     packages/workflow/__init__.py │ (Public exports)
          └─────────────────┬─────────────────┘
                            │
         ┌──────────────────┼──────────────────┐
         │                                     │
┌────────▼──────────────────────────┐ ┌────────▼──────────────────────────┐
│ packages/workflow/tool_registry.py│ │ packages/workflow/tools/base.py   │
│ - ToolResult                      │ │ - Tool (Protocol)                 │
│ - ToolRegistry                    │ └───────────────────────────────────┘
└────────┬──────────────────────────┘
         │ (uses Case entity)
┌────────▼──────────────────────────┐
│ packages/domain/entities.py       │
│ - Case                            │
└───────────────────────────────────┘
```

---

## 2. Component Design Details

### A. `ToolResult` Class (in `packages/workflow/tool_registry.py`)
This value object normalizes the execution output of any tool.

* **Attributes**:
  * `tool_name: str`: Identifier of the executed tool.
  * `success: bool`: True if the execution completed without unhandled exceptions or semantic failures.
  * `output: str`: The text output or serialized payload (e.g., draft contents, retrieval hits).
  * `error_message: Optional[str]`: Populated with descriptive error details if `success` is False.

#### Proposed Code Implementation:
```python
from typing import Optional

class ToolResult:
    """Represents the normalized output of a tool execution."""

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
```

---

### B. `Tool` Protocol (in `packages/workflow/tools/base.py`)
A structural subtyping interface (`typing.Protocol`) with runtime validation via `@runtime_checkable`. Structural subtyping allows tools to be checked dynamically for conformance without requiring them to inherit from a shared class.

* **Attributes**:
  * `name: str`: Unique identifier (e.g., `"search_laws"`).
  * `description: str`: Description of capability for LLM context injection.
  * `parameters: dict`: JSON schema describing the expected input parameters dictionary.
  * `requires_shieldai: bool`: Whether execution requires pre/post-evaluation by intermediate safety guards.
  * `is_readonly: bool`: True if the tool does not mutate case state (e.g., retrieval/search).
  * `timeout_s: float`: Execution timeout budget in seconds.
* **Method**:
  * `async def execute(self, params: Dict[str, Any], case: Case) -> ToolResult`

#### Circular Dependency Resolution
To avoid circular imports (`tools/base.py` imports `ToolResult` from `tool_registry.py`, and `tool_registry.py` imports `Tool` from `tools/base.py`), we use typing annotations with forward references and local runtime imports/TYPE_CHECKING.

#### Proposed Code Implementation:
```python
from typing import Protocol, runtime_checkable, Dict, Any, TYPE_CHECKING
from packages.domain import Case

if TYPE_CHECKING:
    from packages.workflow.tool_registry import ToolResult

@runtime_checkable
class Tool(Protocol):
    """Protocol defining the structural contract for all workflow tools."""
    name: str
    description: str
    parameters: dict
    requires_shieldai: bool
    is_readonly: bool
    timeout_s: float

    async def execute(self, params: Dict[str, Any], case: Case) -> "ToolResult":
        """Executes the tool's deterministic capability asynchronously."""
        ...
```

---

### C. `ToolRegistry` Class (in `packages/workflow/tool_registry.py`)
Acts as a broker for discovering, validating, and executing tools safely.

* **Attributes**:
  * `_tools: Dict[str, Tool]`: Internal registry mapping tool names to conformant objects.
* **Methods**:
  * `register(self, tool: Tool) -> None`: Registers a tool. Checks for duplicate names and protocol conformance.
  * `get(self, name: str) -> Optional[Tool]`: Resolves a tool by name.
  * `async def validate_and_execute(self, name: str, params: Dict[str, Any], case: Case) -> ToolResult`: Validates parameters, enforces execution timeouts via `asyncio.wait_for`, maps errors to domain-specific exceptions, and executes the capability.

---

## 3. Dynamic Parameter Validation Details

Validation ensures that LLM-generated payloads conform strictly to a tool's schema before execution. We propose using **Pydantic V2's `create_model`** to compile parameters schemas dynamically.

### How it works:
1. **Schema Parsing**: Extract `properties` and `required` fields from the tool's JSON schema dictionary.
2. **Type Mapping**: Map JSON Schema types to Python type annotations:
   - `"string"` $\rightarrow$ `str`
   - `"integer"` $\rightarrow$ `int`
   - `"number"` $\rightarrow$ `float`
   - `"boolean"` $\rightarrow$ `bool`
   - `"array"` $\rightarrow$ `List[T]` (resolving item types if defined)
   - `"object"` $\rightarrow$ `dict`
3. **Optional Fields**: Fields not listed in `required` are marked as `Optional[py_type]` and assigned a default of `None` (or their schema-defined default).
4. **Model Creation**: Call `pydantic.create_model` passing:
   - Model name (e.g., `ToolParams_{tool_name}`).
   - `__config__=ConfigDict(extra="forbid")` to strictly block extraneous/undocumented arguments.
   - Built fields dictionary.
5. **Execution**: Instantiate the model with the raw parameters dictionary. If instantiation succeeds, it returns validated values (with defaults populated). If instantiation fails, it raises `ValidationError`, which is mapped to `ToolParameterError`.

---

## 4. Exception Mapping Strategy

The registry acts as a firewall, mapping low-level execution issues into the `packages/workflow/errors.py` hierarchy:

| Condition | Internal Trigger | Workflow Exception Raised | Description |
|---|---|---|---|
| Register duplicate tool | `tool.name in self._tools` | `ToolRegistrationError` | A tool with this name is already registered. |
| Register non-conformant tool | `not isinstance(tool, Tool)` or attribute checks | `ToolRegistrationError` | Tool does not satisfy the structural interface. |
| Executing unregistered tool | `not self.get(name)` | `ToolNotFoundError` | Tool was requested but is not in the registry. |
| Parameter mismatch | Pydantic `ValidationError` | `ToolParameterError` | Missing required fields, type mismatch, or extra parameters. |
| Execution timeout | `asyncio.TimeoutError` | `ToolTimeoutError` | Executing tool exceeded its `timeout_s` budget. |
| Unexpected tool failure | `Exception` (e.g., DB crash, network error) | `ToolExecutionError` | Any other unhandled error inside the tool's execute block. |

---

## 5. Proposed Implementations (Patches)

### Patch 1: `packages/workflow/tools/base.py`
```python
# packages/workflow/tools/base.py
from typing import Protocol, runtime_checkable, Dict, Any, TYPE_CHECKING
from packages.domain import Case

if TYPE_CHECKING:
    from packages.workflow.tool_registry import ToolResult

@runtime_checkable
class Tool(Protocol):
    """Protocol defining the structural contract for all workflow tools."""
    name: str
    description: str
    parameters: dict
    requires_shieldai: bool
    is_readonly: bool
    timeout_s: float

    async def execute(self, params: Dict[str, Any], case: Case) -> "ToolResult":
        """Executes a deterministic capability."""
        ...
```

### Patch 2: `packages/workflow/tool_registry.py`
```python
# packages/workflow/tool_registry.py
import asyncio
from typing import Dict, Any, Optional, List, Type
from pydantic import create_model, Field, ConfigDict, ValidationError

from packages.domain import Case
from packages.workflow.tools.base import Tool
from packages.workflow.errors import (
    ToolRegistrationError,
    ToolNotFoundError,
    ToolParameterError,
    ToolTimeoutError,
    ToolExecutionError,
)

class ToolResult:
    """Represents the execution result of a workflow tool."""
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


class ToolRegistry:
    """Discovery and execution coordinator for workflow tools."""

    def __init__(self) -> None:
        self._tools: Dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        """Registers a tool inside the registry.
        
        Raises ToolRegistrationError if duplicate or non-conformant.
        """
        # 1. Structural runtime checkable protocol check
        if not isinstance(tool, Tool):
            raise ToolRegistrationError(f"Provided tool '{type(tool).__name__}' does not implement the Tool protocol.")
            
        # 2. Strict explicit attribute checks (fallback for uninstantiated annotations)
        required_attrs = ["name", "description", "parameters", "requires_shieldai", "is_readonly", "timeout_s"]
        for attr in required_attrs:
            if not hasattr(tool, attr):
                raise ToolRegistrationError(f"Tool class is missing required attribute '{attr}'.")
        
        if not hasattr(tool, "execute") or not callable(getattr(tool, "execute")):
            raise ToolRegistrationError("Tool class is missing required callable method 'execute'.")

        # 3. Duplicate checks
        if tool.name in self._tools:
            raise ToolRegistrationError(f"A tool with name '{tool.name}' is already registered.")

        self._tools[tool.name] = tool

    def get(self, name: str) -> Optional[Tool]:
        """Resolves a tool by its registered identifier."""
        return self._tools.get(name)

    async def validate_and_execute(self, name: str, params: Dict[str, Any], case: Case) -> ToolResult:
        """Validates inputs and executes the tool within its timeout budget."""
        tool = self.get(name)
        if not tool:
            raise ToolNotFoundError(f"Tool '{name}' is not registered.")

        # Parameter validation
        validated_params = self._validate_params(name, tool.parameters, params)

        # Execution with timeout
        timeout = tool.timeout_s if tool.timeout_s > 0 else 30.0
        try:
            return await asyncio.wait_for(tool.execute(validated_params, case), timeout=timeout)
        except asyncio.TimeoutError as e:
            raise ToolTimeoutError(f"Tool '{name}' execution timed out after {timeout} seconds.") from e
        except ToolExecutionError:
            # Re-raise already parsed workflow execution exceptions
            raise
        except Exception as e:
            raise ToolExecutionError(f"Tool '{name}' failed with unexpected exception: {e}") from e

    def _validate_params(self, tool_name: str, schema: dict, params: Dict[str, Any]) -> Dict[str, Any]:
        """Dynamically parses and validates parameter dictionary using Pydantic V2."""
        if not schema or not isinstance(schema, dict):
            return params

        properties = schema.get("properties", {})
        required = schema.get("required", [])

        fields = {}
        for field_name, field_info in properties.items():
            if not isinstance(field_info, dict):
                continue

            json_type = field_info.get("type", "string")
            description = field_info.get("description")
            default = field_info.get("default", ...)

            # Map JSON types to Python types
            if json_type == "string":
                py_type = str
            elif json_type == "integer":
                py_type = int
            elif json_type == "number":
                py_type = float
            elif json_type == "boolean":
                py_type = bool
            elif json_type == "array":
                items = field_info.get("items", {})
                if isinstance(items, dict) and "type" in items:
                    item_type_str = items.get("type")
                    if item_type_str == "string":
                        item_type = str
                    elif item_type_str == "integer":
                        item_type = int
                    elif item_type_str == "number":
                        item_type = float
                    elif item_type_str == "boolean":
                        item_type = bool
                    else:
                        item_type = Any
                    py_type = List[item_type]
                else:
                    py_type = List[Any]
            elif json_type == "object":
                py_type = dict
            else:
                py_type = Any

            # Resolve required vs optional fields
            if field_name not in required:
                if default is ...:
                    default = None
                py_type = Optional[py_type]

            fields[field_name] = (py_type, Field(default=default, description=description))

        try:
            # Build strict dynamic model (ConfigDict: extra="forbid")
            DynamicModel = create_model(
                f"ToolParams_{tool_name}",
                __config__=ConfigDict(extra="forbid"),
                **fields
            )
            model_instance = DynamicModel(**params)
            return model_instance.model_dump(exclude_unset=False)
        except ValidationError as e:
            raise ToolParameterError(f"Validation failed for tool '{tool_name}' parameters: {e}") from e
```

### Patch 3: `packages/workflow/__init__.py`
Make sure `ToolResult`, `Tool`, and `ToolRegistry` are exported.
```python
# Add to packages/workflow/__init__.py imports and __all__
from packages.workflow.tool_registry import ToolResult, ToolRegistry
from packages.workflow.tools.base import Tool

# Update __all__:
# __all__ = [
#     ...,
#     "ToolResult",
#     "ToolRegistry",
#     "Tool",
# ]
```

---

## 6. Unit Test Suite Design (`packages/workflow/tests/test_tool_registry.py`)

A comprehensive unit test suite is designed below using Python's standard `unittest` library to verify all constraints without mock facade cheats.

### Test Coverage Targets:
1. **Tool Conformance Verification**: Verify duplicate registration raises `ToolRegistrationError`, and registration of objects lacking required attributes/methods raises `ToolRegistrationError`.
2. **Dynamic Pydantic V2 Parameter Validation**:
   - Happy path: Valid arguments pass, defaults populated correctly.
   - Extra fields check: Extraneous fields rejected (`extra="forbid"` configuration validation).
   - Type mismatch: Passing wrong datatypes (e.g., string instead of int) triggers validation error.
   - Missing fields: Omission of fields listed under `required` triggers error.
3. **Execution Pipeline and Exceptions**:
   - Verify non-registered tool raises `ToolNotFoundError`.
   - Verify tool execution timeout triggers `ToolTimeoutError`.
   - Verify unexpected error inside tool `execute()` gets mapped to `ToolExecutionError`.

#### Proposed Test Implementation Design:
```python
import unittest
import asyncio
from typing import Dict, Any, Optional
from packages.domain import Case, Jurisdiction, RetentionState, CaseState
from packages.workflow.tool_registry import ToolRegistry, ToolResult
from packages.workflow.tools.base import Tool
from packages.workflow.errors import (
    ToolRegistrationError,
    ToolNotFoundError,
    ToolParameterError,
    ToolTimeoutError,
    ToolExecutionError,
)

# Conformant Mock Tool for testing
class MockValuedTool:
    def __init__(self, name: str = "mock_tool", timeout_s: float = 1.0) -> None:
        self.name = name
        self.description = "A mock tool for testing"
        self.parameters = {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "limit": {"type": "integer", "default": 10}
            },
            "required": ["query"]
        }
        self.requires_shieldai = False
        self.is_readonly = True
        self.timeout_s = timeout_s

    async def execute(self, params: Dict[str, Any], case: Case) -> ToolResult:
        query = params["query"]
        limit = params["limit"]
        return ToolResult(
            tool_name=self.name,
            success=True,
            output=f"Executed {query} with limit {limit}"
        )


# Non-Conformant Mock Tool (Missing execute method)
class MalformedToolMissingMethod:
    def __init__(self) -> None:
        self.name = "malformed_1"
        self.description = "Missing execute"
        self.parameters = {}
        self.requires_shieldai = False
        self.is_readonly = True
        self.timeout_s = 1.0


# Non-Conformant Mock Tool (Missing attributes)
class MalformedToolMissingAttributes:
    def __init__(self) -> None:
        self.name = "malformed_2"
        # Missing description, parameters etc.

    async def execute(self, params: Dict[str, Any], case: Case) -> ToolResult:
        return ToolResult(self.name, True, "done")


# Slow Mock Tool to force timeout
class SlowMockTool(MockValuedTool):
    async def execute(self, params: Dict[str, Any], case: Case) -> ToolResult:
        await asyncio.sleep(self.timeout_s + 0.2)
        return ToolResult(self.name, True, "done")


# Error-Prone Mock Tool
class FaultyMockTool(MockValuedTool):
    async def execute(self, params: Dict[str, Any], case: Case) -> ToolResult:
        raise ValueError("Database crash simulations")


class TestToolRegistry(unittest.TestCase):
    def setUp(self) -> None:
        self.registry = ToolRegistry()
        self.case = Case(
            id="test-case-123",
            owner="user-456",
            jurisdiction=Jurisdiction.IN,
            language="en",
            retention_state=RetentionState.STANDARD_3YR,
            state=CaseState.OPEN
        )

    def test_register_and_get_success(self) -> None:
        tool = MockValuedTool()
        self.registry.register(tool)
        resolved = self.registry.get("mock_tool")
        self.assertIsNotNone(resolved)
        self.assertEqual(resolved.name, "mock_tool")

    def test_duplicate_registration_raises_error(self) -> None:
        tool1 = MockValuedTool(name="duplicate")
        tool2 = MockValuedTool(name="duplicate")
        self.registry.register(tool1)
        with self.assertRaises(ToolRegistrationError):
            self.registry.register(tool2)

    def test_non_conformant_protocol_raises_error(self) -> None:
        # 1. Missing execute method
        tool1 = MalformedToolMissingMethod()
        with self.assertRaises(ToolRegistrationError):
            self.registry.register(tool1)

        # 2. Missing attributes
        tool2 = MalformedToolMissingAttributes()
        with self.assertRaises(ToolRegistrationError):
            self.registry.register(tool2)

    def test_execute_unregistered_raises_not_found(self) -> None:
        with self.assertRaises(ToolNotFoundError):
            asyncio.run(self.registry.validate_and_execute("non_existent", {}, self.case))

    def test_parameter_validation_happy_path(self) -> None:
        tool = MockValuedTool()
        self.registry.register(tool)
        
        # Omit default param "limit", verify it gets populated
        result = asyncio.run(self.registry.validate_and_execute(
            "mock_tool",
            {"query": "RTI ACT"},
            self.case
        ))
        self.assertTrue(result.success)
        self.assertEqual(result.output, "Executed RTI ACT with limit 10")

        # Pass custom limit value
        result_custom = asyncio.run(self.registry.validate_and_execute(
            "mock_tool",
            {"query": "RTI ACT", "limit": 5},
            self.case
        ))
        self.assertTrue(result_custom.success)
        self.assertEqual(result_custom.output, "Executed RTI ACT with limit 5")

    def test_parameter_validation_missing_required(self) -> None:
        tool = MockValuedTool()
        self.registry.register(tool)
        
        with self.assertRaises(ToolParameterError):
            # "query" field is required
            asyncio.run(self.registry.validate_and_execute("mock_tool", {"limit": 5}, self.case))

    def test_parameter_validation_type_mismatch(self) -> None:
        tool = MockValuedTool()
        self.registry.register(tool)
        
        with self.assertRaises(ToolParameterError):
            # "limit" must be an integer, not a string
            asyncio.run(self.registry.validate_and_execute(
                "mock_tool",
                {"query": "RTI", "limit": "five"},
                self.case
            ))

    def test_parameter_validation_extra_fields_forbidden(self) -> None:
        tool = MockValuedTool()
        self.registry.register(tool)
        
        with self.assertRaises(ToolParameterError):
            # "extra_field" is not defined in properties and extra="forbid" is set
            asyncio.run(self.registry.validate_and_execute(
                "mock_tool",
                {"query": "RTI", "extra_field": "unauthorized"},
                self.case
            ))

    def test_tool_execution_timeout(self) -> None:
        tool = SlowMockTool(name="slow_tool", timeout_s=0.1)
        self.registry.register(tool)

        with self.assertRaises(ToolTimeoutError):
            asyncio.run(self.registry.validate_and_execute(
                "slow_tool",
                {"query": "RTI"},
                self.case
            ))

    def test_tool_execution_unhandled_exception(self) -> None:
        tool = FaultyMockTool(name="faulty_tool")
        self.registry.register(tool)

        with self.assertRaises(ToolExecutionError) as ctx:
            asyncio.run(self.registry.validate_and_execute(
                "faulty_tool",
                {"query": "RTI"},
                self.case
            ))
        self.assertIn("Database crash simulations", str(ctx.exception))
```
