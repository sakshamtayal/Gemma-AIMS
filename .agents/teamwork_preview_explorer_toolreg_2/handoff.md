# Handoff Report: Tool Registry and Protocol Base Design (Milestone 3)

This report details the architectural investigation and design patterns for the **Milestone 3: Tool Registry and Protocol Base** implementation of the `packages/workflow` package.

---

## 1. Observation

Direct observations made in the workspace:
* **Tool Exceptions**: `packages/workflow/errors.py` contains the complete tool-related custom exceptions:
  ```python
  class ToolError(WorkflowException):
      """Base exception for tool-related errors."""
      pass

  class ToolRegistrationError(ToolError):
      """Raised when tool registration fails."""
      pass

  class ToolExecutionError(ToolError):
      """Base exception for errors occurring during tool execution."""
      pass

  class ToolNotFoundError(ToolExecutionError):
      """Raised when a requested tool cannot be found in the registry."""
      pass

  class ToolParameterError(ToolExecutionError):
      """Raised when tool parameter validation fails."""
      pass

  class ToolTimeoutError(ToolExecutionError):
      """Raised when tool execution times out."""
      pass
  ```
* **Base Files**:
  * `packages/workflow/tools/base.py` currently contains:
    ```python
    class BaseTool:
        """Base class for all tools."""
        pass
    ```
  * `packages/workflow/tool_registry.py` currently contains:
    ```python
    class ToolRegistry:
        """Registry for available tools in the workflow."""
        pass
    ```
* **Domain Context**:
  * `packages/domain/entities.py` defines the `Case` entity (class starting at line 311) which holds aggregate case properties used as context.
  * `packages/domain/value_objects.py` defines enums `Jurisdiction` (line 91) and `RetentionState` (line 85) that are required to construct valid `Case` instances.
* **Testing Style**:
  * `packages/workflow/tests/test_errors.py`, `test_config.py`, `test_state_machine.py`, and `test_loop_detector.py` all use Python's standard `unittest` framework.
* **Pydantic V2 Usage**:
  * `packages/ai/interfaces.py` and `packages/ai/pyproject.toml` confirm the project uses `pydantic` version 2 (`pydantic>=2.0.0,<3.0.0`), utilizing features like `BaseModel`, `Field`, `ConfigDict`, `field_validator`, and `field_serializer`.

---

## 2. Logic Chain

1. **Protocol Definition**: The specification requires a `Tool` protocol containing specific attributes (`name`, `description`, `parameters`, `requires_shieldai`, `is_readonly`, `timeout_s`) and an `execute` method. Since `typing.Protocol` and `@runtime_checkable` are the standard way to enforce structural subtyping in Python, we use these to declare the interface in `packages/workflow/tools/base.py`.
2. **Circular Import Resolution**: Since the `execute` method type-hints returning a `ToolResult` (from `tool_registry.py`), and `ToolRegistry` (in `tool_registry.py`) needs to type-hint tools as conforming to `Tool` (from `tools/base.py`), we use forward annotations (`"ToolResult"` as a string annotation) combined with `if TYPE_CHECKING:` in `base.py` to prevent import loops at runtime.
3. **Registration Safeguards**: `ToolRegistry.register` must verify duplicate checks (`tool.name in self._tools`) and protocol conformance. We combine Python's `isinstance(tool, Tool)` with explicit `hasattr` checks for attributes to ensure complete safety before updating the internal `_tools` mapping.
4. **Dynamic Schema Validation**: Tool parameter schemas are represented as JSON Schema dictionaries (OpenAI/ReAct loop standards). To validate input arguments against these schemas without third-party dependencies like `jsonschema`, we write a custom compiler function that maps JSON schema types (`string`, `integer`, `number`, `boolean`, `array`, `object`) to Python types and constructs a dynamic Pydantic V2 model using `pydantic.create_model`. By passing `__config__=ConfigDict(extra="forbid")`, we strictly reject extra undocumented arguments.
5. **Execution Orchestration**: `validate_and_execute` resolves the tool, parses/validates parameters, and wraps tool execution with `asyncio.wait_for`. We catch `asyncio.TimeoutError` and map it to `ToolTimeoutError`, and wrap other unhandled exceptions in `ToolExecutionError` to satisfy the API boundary criteria.
6. **Test Harness Architecture**: To verify duplicate checks, protocol validations, dynamic schema validations, timeouts, and exception handling without modifying the codebase, we design `packages/workflow/tests/test_tool_registry.py` using `unittest`. It defines mock tools (successful, slow, and faulty) to assert against all execution branches.

---

## 3. Caveats

* **Nested Parameters Schema**: The dynamic parameter validator handles standard flat JSON Schemas and array structures (e.g. `List[int]`, `List[str]`). If the tool parameters use highly nested object properties, a recursive schema parser would be needed. Since the 8 core tools for NyayaBot operate on flat inputs (e.g. query, limits, templates), this optimized flat parser is sufficient and avoids performance overhead.
* **Testing Execution**: No tests were executed since the task is strictly read-only exploration and code modification is forbidden. However, the designs conform to the dependencies and configurations verified in other active milestones.

---

## 4. Conclusion

Milestone 3 (Tool Registry and Protocol Base) can be successfully implemented by updating `packages/workflow/tools/base.py`, `packages/workflow/tool_registry.py`, and `packages/workflow/__init__.py` using the detailed Python 3.11+ and Pydantic V2 patterns compiled in the `analysis.md` report.

---

## 5. Verification Method

To verify the implementation once coded:
1. **Run Unit Tests**:
   Execute the test command from the repository root:
   ```bash
   python -m unittest packages/workflow/tests/test_tool_registry.py
   ```
2. **Review Code Paths**:
   Inspect the following files to ensure conformant structure and imports:
   * `packages/workflow/tools/base.py`: Check the `Tool` class inherits from `typing.Protocol` and has `@runtime_checkable` decorator.
   * `packages/workflow/tool_registry.py`: Confirm `ToolResult` attributes match the spec, and `ToolRegistry` enforces Pydantic V2 dynamic parameters validation with `ConfigDict(extra="forbid")`.
3. **Boundary Check**:
   Run the boundary AST verification to ensure no forbidden imports were introduced:
   ```bash
   python -m unittest packages/workflow/tests/test_boundary.py
   ```
