from typing import Dict, Any
from packages.domain import Case
from packages.workflow.tools.base import BaseTool
from packages.workflow.tool_registry import ToolResult


class AskUserTool(BaseTool):
    name = "ask_user"
    description = "Ask the user a question to obtain missing facts or clarify details."
    parameters = {
        "type": "object",
        "properties": {
            "question": {"type": "string", "description": "The clarification question to ask the user"}
        },
        "required": ["question"]
    }
    requires_shieldai = False
    is_readonly = False
    timeout_s = 30.0

    async def execute(self, params: Dict[str, Any], case: Case) -> ToolResult:
        question = params["question"]
        return ToolResult(
            tool_name=self.name,
            success=True,
            output=f"Suspended execution. Clarification requested: '{question}'"
        )
