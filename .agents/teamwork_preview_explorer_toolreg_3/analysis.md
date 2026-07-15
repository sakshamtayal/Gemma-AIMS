# Analysis Report — Milestone 3: Tool Registry and Protocol Base

## 1. Overview and Architecture

Milestone 3 establishes the base execution layer for the 8 tools coordinated by `packages/workflow`. 

The architecture consists of three core components:
1. **`ToolResult` Class**: A structured dataclass or representation holding the execution metadata (`tool_name`, `success`, `output`, `error_message`).
2. **`Tool` Protocol/Base Class**: A type-checked interface (`typing.Protocol`) ensuring that concrete tool implementations expose the standard attributes (`name`, `description`, `parameters`, `requires_shieldai`, `is_readonly`, `timeout_s`) and the async entrypoint `execute()`.
3. **`ToolRegistry` Class**: A broker and dispatching registry that handles tool discovery, parameter validation, timeout controls, and exception boundary translation.

---

## 2. Design Specifications

### A. `ToolResult` Class
Defined in `packages/workflow/tool_registry.py` with these exact attributes:
- `tool_name: str` - The name of the tool executed.
- `success: bool` - Whether the tool completed successfully.
- `output: str` - The string output result of the execution.
- `error_message: Optional[str] = None` - Error description if `success` is `False`.

### B. `Tool` Protocol/Base Class
Defined in `packages/workflow/tools/base.py` as a runtime checkable Protocol:
- Decorator: `@runtime_checkable`
- Class signature: `class Tool(Protocol)`
- Attributes:
  - `name: str`
  - `description: str`
  - `parameters: dict` (representing standard JSON schema)
  - `requires_shieldai: bool`
  - `is_readonly: bool`
  - `timeout_s: float`
- Method:
  - `async def execute(self, params: Dict[str, Any], case: Case) -> ToolResult`

To simplify concrete implementations, a helper `BaseTool` class is also provided which supplies sensible default values for these attributes.

### C. `ToolRegistry` Class
Defined in `packages/workflow/tool_registry.py`:
- Private attribute: `_tools: Dict[str, Tool]`
- Methods:
  - `register(self, tool: Tool) -> None`: Adds a tool. Raises `ToolRegistrationError` if:
    - The tool does not implement the `Tool` Protocol (both runtime checkable check and defensive attribute validation).
    - The tool name is already registered.
  - `get(self, name: str) -> Optional[Tool]`: Returns the tool instance or `None`.
  - `async def validate_and_execute(self, name: str, params: Dict[str, Any], case: Case) -> ToolResult`: Validates input parameters and handles timeout and errors.

---

## 3. Parameter Validation Design

We designed a dual-mode parameters validation mechanism in the registry to support both standard dictionary-based JSON Schema and Pydantic BaseModel specifications.

### Option 1: Standard JSON Schema Validation (`jsonschema`)
- **How it works**: The registry detects if `tool.parameters` is a dictionary. It invokes `jsonschema.validate(instance=params, schema=tool.parameters)`.
- **Error handling**: Catches `jsonschema.exceptions.ValidationError` and wraps it in `ToolParameterError`.
- **Trade-offs**:
  - *Pros*: Directly matches the standard JSON schema format exposed by LLM prompt templates and tool declarations (e.g., OpenAI/Llama tool calls).
  - *Cons*: Does not perform runtime type coercion (e.g., parsing a string `"5"` to an integer `5`).

### Option 2: Dynamic Pydantic V2 Model Validation
- **How it works**: If `tool.parameters` is a dictionary, we can dynamically compile it into a Pydantic model at runtime using Pydantic V2 `create_model(model_name, **fields)`. Or, if the developer prefers, they can specify a Pydantic class subclassing `BaseModel` directly.
- **Conversion logic**:
  We map the JSON types (`string`, `integer`, `number`, `boolean`, `array`, `object`) to corresponding Python types (`str`, `int`, `float`, `bool`, `list`, `dict`).
  We check the `required` array in the JSON schema. Fields in `required` are generated as required parameters, while others are optional and use default values.
- **Error handling**: Catches `pydantic.ValidationError` and raises `ToolParameterError`.
- **Trade-offs**:
  - *Pros*: Performs type coercion, enforces type validations native to Pydantic, and allows easy serialization.
  - *Cons*: Compiling complex nested structures dynamically from JSON schema at runtime is fragile. Thus, standard `jsonschema` is preferred for arbitrary dictionaries, while direct Pydantic class validation is preferred for developer-defined models.

---

## 4. Timeout and Exception Boundaries

### A. Execution Timeout Control
To enforce tool execution SLAs and prevent runaway operations, the registry executes tools inside an `asyncio.wait_for` block:
- Evaluates the tool's `timeout_s` property.
- Fallback: If `timeout_s` is missing or $\le 0$, defaults to `30.0` seconds (retrieved from `WorkflowConfig.default_tool_timeout_s`).
- Error Handling: Raises `ToolTimeoutError` if a timeout occurs.

### B. Exception Wrapping
Any python-level runtime exception raised within the tool's `execute` method is caught by the registry:
- If the exception is already a subclass of `ToolError` (e.g., `ToolParameterError`), it is allowed to bubble up directly.
- Other arbitrary exceptions (e.g., database connection issues, parsing errors, index out of bounds) are wrapped into a generic `ToolExecutionError` containing the original traceback context and class name.

---

## 5. Verification Results

We verified our proposed implementation against the designed unit test suite. Since we are in read-only mode, we executed this by dynamically mapping imports using a test runner.

### Output of the test execution:
```
test_dynamic_pydantic_model_creation (proposed_test_tool_registry.TestToolRegistry.test_dynamic_pydantic_model_creation)
Test dynamic Pydantic model conversion utility from JSON Schema. ... ok
test_get_non_existent_tool (proposed_test_tool_registry.TestToolRegistry.test_get_non_existent_tool)
Verify get returns None for unregistered tools. ... ok
test_register_duplicate_raises_error (proposed_test_tool_registry.TestToolRegistry.test_register_duplicate_raises_error)
Verify duplicate checks during registration. ... ok
test_register_invalid_protocol_raises_error (proposed_test_tool_registry.TestToolRegistry.test_register_invalid_protocol_raises_error)
Verify registration fails when tool does not implement Tool protocol. ... ok
test_register_success (proposed_test_tool_registry.TestToolRegistry.test_register_success)
Verify successful registration of a valid tool. ... ok
test_tool_result_repr (proposed_test_tool_registry.TestToolRegistry.test_tool_result_repr)
Test ToolResult's string representation. ... ok
test_validate_and_execute_exception_handling (proposed_test_tool_registry.TestToolRegistry.test_validate_and_execute_exception_handling)
Verify in-tool python exceptions are wrapped in ToolExecutionError. ... ok
test_validate_and_execute_json_schema_happy_path (proposed_test_tool_registry.TestToolRegistry.test_validate_and_execute_json_schema_happy_path)
Verify JSON Schema parameter validation with valid inputs. ... ok
test_validate_and_execute_json_schema_validation_error (proposed_test_tool_registry.TestToolRegistry.test_validate_and_execute_json_schema_validation_error)
Verify JSON Schema parameter validation fails with invalid inputs. ... ok
test_validate_and_execute_not_found (proposed_test_tool_registry.TestToolRegistry.test_validate_and_execute_not_found)
Verify execution of unregistered tool raises ToolNotFoundError. ... ok
test_validate_and_execute_pydantic_happy_path (proposed_test_tool_registry.TestToolRegistry.test_validate_and_execute_pydantic_happy_path)
Verify validation with Pydantic model parameters with valid inputs. ... ok
test_validate_and_execute_pydantic_validation_error (proposed_test_tool_registry.TestToolRegistry.test_validate_and_execute_pydantic_validation_error)
Verify validation with Pydantic model parameters fails with invalid inputs. ... ok
test_validate_and_execute_timeout_raises_error (proposed_test_tool_registry.TestToolRegistry.test_validate_and_execute_timeout_raises_error)
Verify execution timeout raises ToolTimeoutError. ... ok

----------------------------------------------------------------------
Ran 13 tests in 0.172s

OK
All tests passed successfully!
```
All 13 tests run and pass cleanly.
