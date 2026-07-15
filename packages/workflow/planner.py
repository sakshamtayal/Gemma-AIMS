import json
from typing import Dict, Any, Optional, List
from pydantic import BaseModel, Field

from packages.domain import Case
from packages.ai import InferenceEngine, PromptBuilder
from packages.ai.interfaces import AIRequest
from packages.workflow.errors import ActionParsingError, PromptFormattingError
from packages.workflow.loop_detector import AgentAction


class AgentActionSchema(BaseModel):
    tool_name: str = Field(..., description="The name of the tool to invoke")
    parameters: dict = Field(default_factory=dict, description="Arguments to pass to the tool")
    thought: str = Field(default="", description="The planning reasoning or thoughts behind this action")


class WorkflowPlanner:
    """Translates Case state into AIRequest, calls InferenceEngine with templates, and extracts AgentAction."""

    def __init__(self, engine: InferenceEngine, builder: PromptBuilder):
        self.engine = engine
        self.builder = builder

    async def plan(
        self,
        case: Case,
        history: Optional[List[Any]] = None,
        shieldai_feedback: Optional[str] = None,
    ) -> AgentAction:
        """Determines the next AgentAction by invoking the AI Engine with GBNF-constrained schema."""
        if history is None:
            history = []

        # Get active issue description
        active_issue = "No active issue"
        if case.issues:
            active_issue = case.issues[-1].id

        # Build context projection of the case
        facts_str = "; ".join(f"{f.id}: {f.value} ({f.status.value})" for f in case.facts)
        action_context = f"Case ID: {case.id}, State: {case.state.value}, Facts: {facts_str}"
        if shieldai_feedback:
            action_context += f" | ShieldAI Feedback: {shieldai_feedback}"

        try:
            prompt = self.builder.render(
                template_name="planner",
                context={
                    "active_issue": active_issue,
                    "jurisdiction": case.jurisdiction.value if hasattr(case.jurisdiction, "value") else str(case.jurisdiction),
                    "date": str(case.timeline[-1].event_date) if case.timeline else "unspecified",
                    "action_context": action_context
                },
                history=history,
                max_tokens=1024,
                context_ceiling=8192
            )
        except Exception as e:
            raise PromptFormattingError(f"Failed to format prompt: {str(e)}") from e

        try:
            response = await self.engine.complete(
                prompt=prompt,
                response_schema=AgentActionSchema,
                temperature=0.1,
                max_tokens=1024
            )
        except Exception as e:
            raise ActionParsingError(f"AI generation failed: {str(e)}") from e

        if not response.parsed_proposal:
            try:
                data = json.loads(response.raw_output.strip())
                tool_name = data.get("tool_name")
                parameters = data.get("parameters", {})
                thought = data.get("thought", "")
                if not tool_name:
                    raise ActionParsingError("Parsed JSON lacks tool_name")
                return AgentAction(tool_name=tool_name, parameters=parameters, thought=thought)
            except Exception as e:
                raise ActionParsingError(
                    f"Failed to parse Action output: {response.raw_output}. Error: {str(e)}"
                ) from e

        proposal = response.parsed_proposal
        return AgentAction(
            tool_name=proposal.get("tool_name", ""),
            parameters=proposal.get("parameters", {}),
            thought=proposal.get("thought", "")
        )
