from typing import Protocol, runtime_checkable, Dict, Any, TYPE_CHECKING

if TYPE_CHECKING:
    from packages.domain.entities import Case
    from packages.workflow.tool_registry import ToolResult


@runtime_checkable
class Tool(Protocol):
    """Protocol defining the interface for all workflow tools."""

    name: str
    description: str
    parameters: Dict[str, Any]
    requires_shieldai: bool
    is_readonly: bool
    timeout_s: float

    async def execute(self, params: Dict[str, Any], case: "Case") -> "ToolResult":
        """Executes the tool with the given parameters and case context."""
        ...


class BaseTool:
    """Base class for all tools with default implementations."""

    name: str = ""
    description: str = ""
    parameters: Dict[str, Any] = {}
    requires_shieldai: bool = False
    is_readonly: bool = True
    timeout_s: float = 30.0

    async def execute(self, params: Dict[str, Any], case: "Case") -> "ToolResult":
        """Executes the tool. Must be overridden by subclasses."""
        raise NotImplementedError("Subclasses must implement execute")
