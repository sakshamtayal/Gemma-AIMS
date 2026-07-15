import hashlib
from typing import Dict, Any

from packages.domain import Case, Citation
from packages.domain.value_objects import AuthorityAnchor
from packages.workflow.tools.base import BaseTool
from packages.workflow.tool_registry import ToolResult
from packages.shieldai.citation.verifier import CitationVerifier


class VerifyCitationTool(BaseTool):
    name = "verify_citation"
    description = "Verify a citation's existence and integrity against the legal corpus."
    parameters = {
        "type": "object",
        "properties": {
            "statute": {"type": "string", "description": "The statute name (e.g. BNS, BNSS, BSA)"},
            "section": {"type": "string", "description": "The section identifier (e.g. 302)"},
            "paragraph": {"type": "string", "description": "Optional paragraph number", "default": ""},
            "page": {"type": "integer", "description": "Optional page number", "default": 0}
        },
        "required": ["statute", "section"]
    }
    requires_shieldai = True
    is_readonly = True
    timeout_s = 30.0

    def __init__(self, verifier: CitationVerifier):
        self._verifier = verifier

    async def execute(self, params: Dict[str, Any], case: Case) -> ToolResult:
        try:
            statute = params["statute"]
            section = params["section"]
            paragraph = params.get("paragraph", "")
            page = params.get("page", 0)

            anchor = AuthorityAnchor(
                source_collection=statute,
                version_id=f"{statute}_{section}",
                section=section,
                paragraph=paragraph,
                page=page
            )
            citation = Citation(
                id=f"cit-{hashlib.sha256(f'{statute}_{section}'.encode()).hexdigest()[:12]}",
                anchor=anchor,
                verification_result=None
            )

            result = self._verifier.verify(citation, case.jurisdiction)
            
            if result.exists and result.integrity_ok:
                return ToolResult(
                    tool_name=self.name,
                    success=True,
                    output=f"Citation '{statute} {section}' verified successfully. exists=True, integrity_ok=True."
                )
            else:
                err_msg = "; ".join(result.errors) if result.errors else "integrity check failed"
                return ToolResult(
                    tool_name=self.name,
                    success=False,
                    output=f"Citation verification failed: {err_msg}",
                    error_message=err_msg
                )
        except Exception as e:
            return ToolResult(
                tool_name=self.name,
                success=False,
                output="",
                error_message=f"Verification failed: {type(e).__name__}: {str(e)}"
            )
