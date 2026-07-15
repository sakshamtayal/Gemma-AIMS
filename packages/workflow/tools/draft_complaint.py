from typing import Dict, Any

from packages.domain import Case, Draft
from packages.domain.value_objects import VerificationState, ApprovalState
from packages.workflow.tools.base import BaseTool
from packages.workflow.tool_registry import ToolResult


class DraftComplaintTool(BaseTool):
    name = "draft_complaint"
    description = "Draft a formal legal complaint."
    parameters = {
        "type": "object",
        "properties": {
            "draft_id": {"type": "string", "description": "The unique draft identifier"},
            "template_version": {"type": "string", "description": "Version of the complaint template", "default": "1.0"},
            "fact_bindings": {"type": "object", "description": "Map of key-value fact bindings for the template"}
        },
        "required": ["draft_id", "fact_bindings"]
    }
    requires_shieldai = False
    is_readonly = False
    timeout_s = 30.0

    async def execute(self, params: Dict[str, Any], case: Case) -> ToolResult:
        try:
            draft_id = params["draft_id"]
            template_version = params.get("template_version", "1.0")
            fact_bindings = params["fact_bindings"]

            draft = Draft(
                id=draft_id,
                template_version=template_version,
                verification_state=VerificationState.PENDING,
                approval_state=ApprovalState.DRAFT,
                fact_bindings=fact_bindings,
                placeholders=()
            )
            case._append_draft(draft)
            object.__setattr__(case, "revision", case.revision + 1)
            
            return ToolResult(
                tool_name=self.name,
                success=True,
                output=f"Complaint draft '{draft_id}' (version {template_version}) created successfully."
            )
        except Exception as e:
            return ToolResult(
                tool_name=self.name,
                success=False,
                output="",
                error_message=f"Drafting complaint failed: {type(e).__name__}: {str(e)}"
            )
