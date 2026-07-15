import asyncio
from typing import Dict, Any, Optional, Type, Union
from pydantic import BaseModel

from packages.domain import Case
from packages.workflow.errors import (
    ToolRegistrationError,
    ToolNotFoundError,
    ToolParameterError,
    ToolExecutionError,
    ToolTimeoutError,
    ToolError,
)
from packages.workflow.tools.base import Tool


class ToolResult:
    """Represents the outcome of a tool execution."""

    def __init__(
        self,
        tool_name: str,
        success: bool,
        output: Any,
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

        # 2. Check for duplicate name
        if tool.name in self._tools:
            raise ToolRegistrationError(
                f"Tool with name '{tool.name}' is already registered."
            )

        # 3. Check for existence and type of required attributes
        required_attrs = {
            "description": str,
            "requires_shieldai": bool,
            "is_readonly": bool,
            "timeout_s": (int, float)
        }
        for attr, expected_type in required_attrs.items():
            if not hasattr(tool, attr):
                raise ToolRegistrationError(
                    f"Tool does not implement the protocol: missing '{attr}' attribute."
                )
            val = getattr(tool, attr)
            if not isinstance(val, expected_type):
                raise ToolRegistrationError(
                    f"Tool attribute '{attr}' must be of type {expected_type}."
                )

        if not hasattr(tool, "parameters"):
            raise ToolRegistrationError(
                "Tool does not implement the protocol: missing 'parameters' attribute."
            )
        
        # parameters should be dict or subclass of BaseModel
        if not (isinstance(tool.parameters, dict) or (isinstance(tool.parameters, type) and issubclass(tool.parameters, BaseModel))):
            raise ToolRegistrationError(
                "Tool parameters must be a dictionary or a Pydantic BaseModel subclass."
            )

        # 4. Check execute method
        if not hasattr(tool, "execute") or not callable(getattr(tool, "execute")):
            raise ToolRegistrationError(
                "Tool does not implement the protocol: missing or non-callable 'execute' method."
            )

        # 5. Check protocol compliance using isinstance
        if not isinstance(tool, Tool):
            raise ToolRegistrationError(
                f"Tool '{tool.name}' does not implement the Tool Protocol."
            )

        self._tools[tool.name] = tool

    def get(self, name: str) -> Optional[Tool]:
        """Returns the registered tool by name, or None if not found."""
        return self._tools.get(name)

    @staticmethod
    def _create_dynamic_pydantic_model(schema: Dict[str, Any], model_name: str = "DynamicToolParameters") -> Type[BaseModel]:
        """Converts a standard JSON Schema dictionary into a dynamic Pydantic BaseModel class."""
        from pydantic import create_model, Field
        from typing import Optional, Union, Any, List, Dict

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
            
            if isinstance(json_type, list):
                py_types = []
                for jt in json_type:
                    if jt == "null":
                        continue
                    py_types.append(type_mapping.get(jt, Any))
                if len(py_types) == 1:
                    py_type = py_types[0]
                elif len(py_types) > 1:
                    py_type = Union[tuple(py_types)]
                else:
                    py_type = Any
                is_nullable = "null" in json_type
            else:
                py_type = type_mapping.get(json_type, Any)
                is_nullable = False

            default_val = field_info.get("default", None)
            description = field_info.get("description", "")

            if field_name in required:
                if is_nullable:
                    fields[field_name] = (Optional[py_type], Field(..., description=description))
                else:
                    fields[field_name] = (py_type, Field(..., description=description))
            else:
                if default_val is not None:
                    fields[field_name] = (py_type, Field(default=default_val, description=description))
                else:
                    fields[field_name] = (Optional[py_type], Field(default=None, description=description))

        return create_model(model_name, **fields)

    def _validate_and_parse_parameters(self, tool: Tool, params: Dict[str, Any]) -> Dict[str, Any]:
        """Validates input parameters against the tool's parameter schema.

        Dynamically compiles JSON Schema to Pydantic model or uses predefined model.
        Returns the parsed and coerced parameter dictionary.
        """
        from pydantic import ValidationError

        schema = tool.parameters

        if isinstance(schema, dict):
            try:
                # Compile to dynamic Pydantic model
                model_cls = self._create_dynamic_pydantic_model(schema)
                model_instance = model_cls.model_validate(params)
                return model_instance.model_dump(exclude_unset=False)
            except ValidationError as e:
                raise ToolParameterError(
                    f"Parameter validation failed for tool '{tool.name}': {e}"
                ) from e
        elif isinstance(schema, type) and issubclass(schema, BaseModel):
            try:
                model_instance = schema.model_validate(params)
                return model_instance.model_dump(exclude_unset=False)
            except ValidationError as e:
                raise ToolParameterError(
                    f"Parameter validation failed for tool '{tool.name}': {e}"
                ) from e
        else:
            raise ToolParameterError(
                f"Unsupported parameter schema type '{type(schema)}' for tool '{tool.name}'."
            )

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

        # 2. Validate and coerce parameters
        parsed_params = self._validate_and_parse_parameters(tool, params)

        # 3. Determine timeout value
        timeout = tool.timeout_s if getattr(tool, "timeout_s", 0) > 0 else 30.0

        # 4. Safe async execution
        try:
            result = await asyncio.wait_for(tool.execute(parsed_params, case), timeout=timeout)
            if not isinstance(result, ToolResult):
                raise ToolExecutionError(
                    f"Tool '{name}' did not return a ToolResult object (returned type: {type(result)})."
                )
            return result
        except asyncio.TimeoutError as e:
            raise ToolTimeoutError(
                f"Tool '{name}' execution timed out after {timeout} seconds."
            ) from e
        except ToolError:
            # Let existing ToolError hierarchy propagate (ToolParameterError, etc.)
            raise
        except Exception as e:
            raise ToolExecutionError(
                f"Error occurred during execution of tool '{name}': {type(e).__name__}: {str(e)}"
            ) from e
