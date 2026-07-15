import unittest
from unittest.mock import MagicMock
import asyncio
import sqlite3

from packages.domain import Case
from packages.domain.value_objects import Jurisdiction, RetentionState, Actor, ActorRole
from packages.domain.lifecycle import CaseState
from packages.database.interfaces import CaseRepository
from packages.shieldai import InputGuard, IntermediateGuard, OutputGuard
from packages.shieldai._types import InputVerdict, IntermediateVerdict, OutputVerdict
from packages.ai import InferenceEngine, PromptBuilder
from packages.ai.interfaces import AIResponse
from packages.workflow.config import WorkflowConfig
from packages.workflow.orchestrator import Orchestrator, AgentResponse
from packages.workflow.tool_registry import ToolRegistry, ToolResult
from packages.workflow.tools import TerminateTool


class MockCaseRepository(CaseRepository):
    def __init__(self, case: Case):
        self.case = case
        self.saved_cases = []

    def get(self, case_id: str) -> Case:
        return self.case

    def save(self, case: Case, expected_revision: int, idempotency_key: str) -> Case:
        self.saved_cases.append((case, expected_revision, idempotency_key))
        return case


class TestWorkflowOrchestrator(unittest.TestCase):
    def setUp(self):
        self.case = Case(
            id="c1",
            owner="owner-1",
            jurisdiction=Jurisdiction.IN,
            language="en",
            retention_state=RetentionState.STANDARD_3YR,
            state=CaseState.INTAKE
        )
        self.actor = Actor(actor_id="owner-1", role=ActorRole.OWNER)

    def test_react_loop_terminates_successfully(self):
        repo = MockCaseRepository(self.case)
        engine = MagicMock(spec=InferenceEngine)
        builder = MagicMock(spec=PromptBuilder)
        input_g = MagicMock(spec=InputGuard)
        inter_g = MagicMock(spec=IntermediateGuard)
        output_g = MagicMock(spec=OutputGuard)
        
        # Setup mocks
        input_g.verify.return_value = InputVerdict(allowed=True)
        inter_g.verify.return_value = IntermediateVerdict(allowed=True, citation_results=(), grounding_results=())
        output_g.verify.return_value = OutputVerdict(allowed=True, sanitized_output="Finished resolution", disclaimer_present=True)

        builder.render.return_value = "rendered"
        ai_resp = AIResponse(
            raw_output='{"tool_name": "terminate", "parameters": {"resolution": "done"}, "thought": "finish"}',
            parsed_proposal={"tool_name": "terminate", "parameters": {"resolution": "done"}, "thought": "finish"},
            input_tokens_used=10,
            output_tokens_used=10,
            latency_ms=1.5
        )
        async def dummy_complete(*args, **kwargs):
            return ai_resp
        engine.complete = dummy_complete

        registry = ToolRegistry()
        registry.register(TerminateTool())

        config = WorkflowConfig(input_guard_enabled=True, transactional_commit=False)
        orchestrator = Orchestrator(
            case_repo=repo,
            conn=sqlite3.connect(":memory:"),
            engine=engine,
            prompt_builder=builder,
            input_guard=input_g,
            intermediate_guard=inter_g,
            output_guard=output_g,
            tool_registry=registry,
            config=config
        )

        res = asyncio.run(orchestrator.process(
            case_id="c1",
            user_input="help me solve this",
            actor=self.actor,
            correlation_id="corr-1",
            idempotency_key="key-1"
        ))

        self.assertEqual(res.status, "completed")
        self.assertEqual(res.steps_taken, 1)
        self.assertEqual(res.final_output, "Finished resolution")
        self.assertEqual(len(repo.saved_cases), 0) # save is not called on terminate tool without step progress commits

    def test_input_guard_denied(self):
        repo = MockCaseRepository(self.case)
        engine = MagicMock(spec=InferenceEngine)
        builder = MagicMock(spec=PromptBuilder)
        input_g = MagicMock(spec=InputGuard)
        inter_g = MagicMock(spec=IntermediateGuard)
        output_g = MagicMock(spec=OutputGuard)

        input_g.verify.return_value = InputVerdict(allowed=False, blocked_reason="Safety violation")

        orchestrator = Orchestrator(
            case_repo=repo,
            conn=sqlite3.connect(":memory:"),
            engine=engine,
            prompt_builder=builder,
            input_guard=input_g,
            intermediate_guard=inter_g,
            output_guard=output_g,
            tool_registry=ToolRegistry(),
            config=WorkflowConfig(input_guard_enabled=True, transactional_commit=False)
        )

        res = asyncio.run(orchestrator.process(
            case_id="c1",
            user_input="unsafe request",
            actor=self.actor,
            correlation_id="corr-1",
            idempotency_key="key-1"
        ))

        self.assertEqual(res.status, "escalated")
        self.assertEqual(res.steps_taken, 0)
        self.assertEqual(self.case.state, CaseState.ESCALATED)
        self.assertEqual(len(repo.saved_cases), 1)

if __name__ == "__main__":
    unittest.main()
