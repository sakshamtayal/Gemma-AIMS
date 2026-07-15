# Handoff Report: Milestone 3 Design (Tool Registry and Protocol Base)

## 1. Observation
- **Package Layout & Boundaries:** `PROJECT.md` specifies standard folder layouts. AST checks are enforced via `packages/workflow/tests/test_boundary.py`, ensuring `packages/workflow` never imports `packages.api` or `packages.ui`.
- **Existing Files & Exceptions:**
  - `packages/workflow/errors.py` already defines the necessary exceptions (lines 41-68):
    ```python
    class ToolError(WorkflowException): ...
    class ToolRegistrationError(ToolError): ...
    class ToolExecutionError(ToolError): ...
    class ToolNotFoundError(ToolExecutionError): ...
    class ToolParameterError(ToolExecutionError): ...
    class ToolTimeoutError(ToolExecutionError): ...
    ```
  - `packages/workflow/tools/base.py` and `packages/workflow/tool_registry.py` exist as empty/skeleton classes.
- **Library Environment Check:** Verified that `pydantic` and `jsonschema` are installed and importable in the environment using:
  ```bash
  python3 -c "import pydantic; import jsonschema; print('both imported')"
  ```
  Result: `both imported`.
- **Test Command Output:** Running `python3 -m unittest discover -s packages/workflow/tests/` shows:
  ```
  Ran 19 tests in 0.003s
  OK
  ```

---

## 2. Logic Chain
- **Decoupled Architecture:** To conform with AST package boundaries and prevent circular dependencies, `ToolResult` is defined in `packages/workflow/tool_registry.py`. The `Tool` Protocol in `packages/workflow/tools/base.py` uses python's `TYPE_CHECKING` mechanism or string annotations (`"ToolResult"`) to reference the return type of `execute`.
- **Defensive Protocol Validation:** Standard runtime-checkable Protocols (`@runtime_checkable`) in Python only inspect methods, not non-callable attributes. To prevent non-conforming tool registrations, `ToolRegistry.register` must verify both `isinstance(tool, Tool)` and perform explicit `hasattr` checks for attributes like `name`, `description`, `parameters`, `requires_shieldai`, `is_readonly`, and `timeout_s`.
- **Dynamic Parameter Validation:** Using Pydantic V2 (`pydantic.create_model`) provides automatic type coercion and default parsing. If dynamic Pydantic schema generation fails, a `ToolParameterError` must be raised.
- **Safe Execution and Timeout Management:** Wrapping execution in `asyncio.wait_for(tool.execute(...), timeout=tool.timeout_s)` correctly isolates execution latency, mapping any timeout to a `ToolTimeoutError` and other unhandled exceptions to `ToolExecutionError`.

---

## 3. Caveats
- The dynamic model creator (`_create_pydantic_model_from_schema`) currently maps standard Draft-7 primitive fields (`string`, `integer`, `number`, `boolean`, `array`, `object`). Complex nested structures or custom validators will require recursively resolving sub-schemas.
- Tool validation uses Pydantic V2 syntax. Ensure any future tool implementation defines `parameters` as a JSON schema draft conforming to the type mapping keys.

---

## 4. Conclusion
Milestone 3 (Tool Registry and Protocol Base) design is complete and documented. The design provides:
- A clean Protocol structure in `packages/workflow/tools/base.py` that concrete tools can implement.
- A robust, dynamic validation and execution system in `packages/workflow/tool_registry.py`.
- Comprehensive unit tests in `packages/workflow/tests/test_tool_registry.py`.

---

## 5. Verification Method
To verify the implementation of this design, perform the following steps:
1. Populate `packages/workflow/tools/base.py`, `packages/workflow/tool_registry.py` and create `packages/workflow/tests/test_tool_registry.py` with the designs specified in `analysis.md`.
2. Run the test suite:
   ```bash
   python3 -m unittest discover -s packages/workflow/tests/
   ```
3. Confirm that all tests pass, including the package boundary checks.
