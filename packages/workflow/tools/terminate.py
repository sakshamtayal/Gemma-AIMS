from typing import Dict, Any
from packages.domain import Case
from packages.workflow.tools.base import BaseTool
from packages.workflow.tool_registry import ToolResult


class TerminateTool(BaseTool):
    name = "terminate"
    description = "Conclude the workflow execution loop and return the final resolution."
    parameters = {
        "type": "object",
        "properties": {
            "resolution": {"type": "string", "description": "The final resolution description or draft outcome"}
        },
        "required": ["resolution"]
    }
    requires_shieldai = False
    is_readonly = False
    timeout_s = 30.0

    async def execute(self, params: Dict[str, Any], case: Case) -> ToolResult:
        resolution = params["resolution"]
        return ToolResult(
            tool_name=self.name,
            success=True,
            output=f"Loop terminated. Final resolution: {resolution}"
        )
