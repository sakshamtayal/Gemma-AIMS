from typing import Protocol, runtime_checkable, Dict, Any, TYPE_CHECKING
from packages.domain import Case

if TYPE_CHECKING:
    from packages.workflow.tool_registry import ToolResult


@runtime_checkable
class Tool(Protocol):
    """Protocol defining the interface for all workflow tools."""

    name: str
    description: str
    parameters: dict
    requires_shieldai: bool
    is_readonly: bool
    timeout_s: float

    async def execute(self, params: Dict[str, Any], case: Case) -> "ToolResult":
        """Executes a deterministic capability of the tool.

        Args:
            params: Dictionary of parameters for tool execution.
            case: The active Case domain model aggregate root.

        Returns:
            A ToolResult object containing execution status and output.
        """
        ...


class BaseTool:
    """Base class for all tools that implements default behaviors."""

    name: str = ""
    description: str = ""
    parameters: dict = {}
    requires_shieldai: bool = False
    is_readonly: bool = True
    timeout_s: float = 30.0

    async def execute(self, params: Dict[str, Any], case: Case) -> "ToolResult":
        """Base implementation of execute. Must be overridden by subclasses."""
        raise NotImplementedError("Subclasses must implement execute")
