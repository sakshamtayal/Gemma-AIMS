import unittest
from unittest.mock import MagicMock
import asyncio

from packages.domain import Case
from packages.domain.value_objects import Jurisdiction, RetentionState
from packages.ai import InferenceEngine, PromptBuilder
from packages.ai.interfaces import AIResponse
from packages.workflow.planner import WorkflowPlanner, AgentActionSchema
from packages.workflow.loop_detector import AgentAction


class TestWorkflowPlanner(unittest.TestCase):
    def setUp(self):
        self.case = Case(
            id="c1",
            owner="owner-1",
            jurisdiction=Jurisdiction.IN,
            language="en",
            retention_state=RetentionState.STANDARD_3YR
        )

    def test_plan_parsed_success(self):
        mock_engine = MagicMock(spec=InferenceEngine)
        mock_builder = MagicMock(spec=PromptBuilder)

        mock_builder.render.return_value = "system prompt rendering"
        
        ai_resp = AIResponse(
            raw_output='{"tool_name": "search_laws", "parameters": {"query": "murder"}, "thought": "need to search BNS"}',
            parsed_proposal={"tool_name": "search_laws", "parameters": {"query": "murder"}, "thought": "need to search BNS"},
            input_tokens_used=10,
            output_tokens_used=10,
            latency_ms=1.5
        )
        async def dummy_complete(*args, **kwargs):
            return ai_resp
        mock_engine.complete = dummy_complete

        planner = WorkflowPlanner(mock_engine, mock_builder)
        action = asyncio.run(planner.plan(self.case))

        self.assertEqual(action.tool_name, "search_laws")
        self.assertEqual(action.parameters, {"query": "murder"})
        self.assertEqual(action.thought, "need to search BNS")
        mock_builder.render.assert_called_once()

    def test_plan_raw_fallback_parsing(self):
        mock_engine = MagicMock(spec=InferenceEngine)
        mock_builder = MagicMock(spec=PromptBuilder)

        mock_builder.render.return_value = "rendered"
        ai_resp = AIResponse(
            raw_output='{"tool_name": "terminate", "parameters": {"resolution": "done"}, "thought": "finish"}',
            parsed_proposal=None,
            input_tokens_used=10,
            output_tokens_used=10,
            latency_ms=1.5
        )
        async def dummy_complete(*args, **kwargs):
            return ai_resp
        mock_engine.complete = dummy_complete

        planner = WorkflowPlanner(mock_engine, mock_builder)
        action = asyncio.run(planner.plan(self.case))
        self.assertEqual(action.tool_name, "terminate")
        self.assertEqual(action.parameters, {"resolution": "done"})

if __name__ == "__main__":
    unittest.main()
