import asyncio
from typing import Dict, Any, Optional, Type, Union
from packages.domain import Case
from packages.workflow.errors import (
    ToolRegistrationError,
    ToolNotFoundError,
    ToolParameterError,
    ToolExecutionError,
    ToolTimeoutError,
    ToolError
)
from packages.workflow.tools.base import Tool


class ToolResult:
    """Represents the outcome of a tool execution."""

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


class ToolRegistry:
    """Registry for discovering, registering, validating, and executing workflow tools."""

    def __init__(self) -> None:
        self._tools: Dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        """Registers a tool in the registry.

        Args:
            tool: An instance implementing the Tool Protocol.

        Raises:
            ToolRegistrationError: If the tool name is already registered,
                                  is invalid, or does not implement the protocol.
        """
        # 1. Validate name
        if not hasattr(tool, "name") or not isinstance(tool.name, str) or not tool.name.strip():
            raise ToolRegistrationError("Tool name must be a non-empty string.")

        # 2. Check protocol implementation via isinstance
        if not isinstance(tool, Tool):
            raise ToolRegistrationError(
                f"Tool '{tool.name}' does not implement the Tool Protocol."
            )

        # 3. Double-check all required attributes and methods exist (defensive check)
        required_attrs = ["name", "description", "parameters", "requires_shieldai", "is_readonly", "timeout_s"]
        for attr in required_attrs:
            if not hasattr(tool, attr):
                raise ToolRegistrationError(
                    f"Tool '{tool.name}' does not implement the protocol: missing '{attr}' attribute."
                )

        if not hasattr(tool, "execute") or not callable(getattr(tool, "execute")):
            raise ToolRegistrationError(
                f"Tool '{tool.name}' does not implement the protocol: missing or non-callable 'execute' method."
            )

        # 4. Check for duplicates
        if tool.name in self._tools:
            raise ToolRegistrationError(
                f"Tool with name '{tool.name}' is already registered."
            )

        self._tools[tool.name] = tool

    def get(self, name: str) -> Optional[Tool]:
        """Returns the registered tool by name, or None if not found."""
        return self._tools.get(name)

    def _validate_parameters(self, tool: Tool, params: Dict[str, Any]) -> None:
        """Validates the input parameters against the tool's parameter schema.

        Supports:
        1. JSON Schema validation (if tool.parameters is a dictionary)
        2. Pydantic BaseModel validation (if tool.parameters is a Pydantic model class)

        Raises:
            ToolParameterError: If validation fails.
        """
        import jsonschema
        from jsonschema.exceptions import ValidationError
        from pydantic import BaseModel, ValidationError as PydanticValidationError

        schema = tool.parameters

        if isinstance(schema, dict):
            try:
                jsonschema.validate(instance=params, schema=schema)
            except ValidationError as e:
                raise ToolParameterError(
                    f"Parameter validation failed for tool '{tool.name}': {e.message}"
                ) from e
        elif isinstance(schema, type) and issubclass(schema, BaseModel):
            try:
                schema(**params)
            except PydanticValidationError as e:
                raise ToolParameterError(
                    f"Parameter validation failed for tool '{tool.name}': {str(e)}"
                ) from e
        else:
            raise ToolParameterError(
                f"Unsupported parameter schema type '{type(schema)}' for tool '{tool.name}'. "
                "Must be a JSON schema dictionary or a Pydantic BaseModel subclass."
            )

    @staticmethod
    def _create_dynamic_pydantic_model(schema: Dict[str, Any], model_name: str = "DynamicToolParameters") -> Type[Any]:
        """Converts a standard JSON Schema dictionary into a dynamic Pydantic BaseModel class."""
        from pydantic import create_model, Field

        properties = schema.get("properties", {})
        required = schema.get("required", [])

        type_mapping = {
            "string": str,
            "integer": int,
            "number": float,
            "boolean": bool,
            "array": list,
            "object": dict,
        }

        fields = {}
        for field_name, field_info in properties.items():
            json_type = field_info.get("type", "string")
            py_type = type_mapping.get(json_type, Any)

            default_val = field_info.get("default", None)
            description = field_info.get("description", "")

            if field_name in required:
                fields[field_name] = (py_type, Field(..., description=description))
            else:
                fields[field_name] = (Optional[py_type], Field(default=default_val, description=description))

        return create_model(model_name, **fields)

    async def validate_and_execute(
        self,
        name: str,
        params: Dict[str, Any],
        case: Case
    ) -> ToolResult:
        """Looks up a tool, validates its arguments, and executes it.

        Args:
            name: Name of the tool to execute.
            params: Dictionary of parameters to pass to the tool.
            case: The active Case domain model aggregate root.

        Returns:
            A ToolResult representing the result of tool execution.

        Raises:
            ToolNotFoundError: If the tool is not registered.
            ToolParameterError: If parameter validation fails.
            ToolTimeoutError: If the execution times out.
            ToolExecutionError: If any other error occurs during execution.
        """
        # 1. Lookup the tool
        tool = self.get(name)
        if not tool:
            raise ToolNotFoundError(f"Tool '{name}' not found in registry.")

        # 2. Validate parameters
        self._validate_parameters(tool, params)

        # 3. Determine timeout value (fallback to 30.0 if not set or <= 0)
        timeout = tool.timeout_s if getattr(tool, "timeout_s", 0) > 0 else 30.0

        # 4. Execute the tool within a timeout block
        try:
            result = await asyncio.wait_for(tool.execute(params, case), timeout=timeout)
            if not isinstance(result, ToolResult):
                raise ToolExecutionError(
                    f"Tool '{name}' did not return a ToolResult object (returned type: {type(result)})."
                )
            return result
        except asyncio.TimeoutError as e:
            raise ToolTimeoutError(
                f"Tool '{name}' execution timed out after {timeout} seconds."
            ) from e
        except Exception as e:
            # Let ToolError exceptions (like ToolParameterError) bubble up without wrapping
            if isinstance(e, ToolError):
                raise e
            raise ToolExecutionError(
                f"Error occurred during execution of tool '{name}': {type(e).__name__}: {str(e)}"
            ) from e
