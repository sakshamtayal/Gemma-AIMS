import unittest
from unittest.mock import MagicMock
import asyncio

from packages.domain import Case
from packages.domain.value_objects import Jurisdiction, RetentionState, VerificationState, ApprovalState
from packages.rag.interfaces import RetrievalEngine, RetrievalChunk
from packages.shieldai.citation.verifier import CitationVerifier
from packages.shieldai._types import CitationResult
from packages.workflow.tools import (
    SearchLawsTool,
    SearchJudgmentsTool,
    AskUserTool,
    DraftNoticeTool,
    DraftRTITool,
    DraftComplaintTool,
    VerifyCitationTool,
    TerminateTool
)


class TestWorkflowTools(unittest.TestCase):
    def setUp(self):
        self.case = Case(
            id="c1",
            owner="owner-1",
            jurisdiction=Jurisdiction.IN,
            language="en",
            retention_state=RetentionState.STANDARD_3YR
        )

    def test_search_laws(self):
        mock_engine = MagicMock(spec=RetrievalEngine)
        chunk = RetrievalChunk("IPC_302", "IPC", None, "Section 302", "Murder text", [], {"hierarchy": "Chapter Life"})
        async def dummy_retrieve(*args, **kwargs):
            return [chunk]
        mock_engine.retrieve_relevant_contexts = dummy_retrieve

        tool = SearchLawsTool(mock_engine)
        res = asyncio.run(tool.execute({"query": "murder"}, self.case))
        self.assertTrue(res.success)
        self.assertIn("Murder text", res.output)

    def test_search_judgments(self):
        mock_engine = MagicMock(spec=RetrievalEngine)
        chunk = RetrievalChunk("J_1", "Judgments", None, "Case ABC", "Verdict text", [], {})
        async def dummy_retrieve(*args, **kwargs):
            return [chunk]
        mock_engine.retrieve_relevant_contexts = dummy_retrieve

        tool = SearchJudgmentsTool(mock_engine)
        res = asyncio.run(tool.execute({"query": "landlord dispute"}, self.case))
        self.assertTrue(res.success)
        self.assertIn("Verdict text", res.output)

    def test_ask_user(self):
        tool = AskUserTool()
        res = asyncio.run(tool.execute({"question": "Are you a tenant?"}, self.case))
        self.assertTrue(res.success)
        self.assertIn("Clarification requested", res.output)

    def test_draft_notice(self):
        tool = DraftNoticeTool()
        res = asyncio.run(tool.execute({"draft_id": "d1", "fact_bindings": {"name": "Bob"}}, self.case))
        self.assertTrue(res.success)
        self.assertEqual(len(self.case.drafts), 1)
        self.assertEqual(self.case.drafts[0].fact_bindings["name"], "Bob")

    def test_draft_rti(self):
        tool = DraftRTITool()
        res = asyncio.run(tool.execute({"draft_id": "d2", "fact_bindings": {"dept": "DDA"}}, self.case))
        self.assertTrue(res.success)
        self.assertEqual(len(self.case.drafts), 1)

    def test_draft_complaint(self):
        tool = DraftComplaintTool()
        res = asyncio.run(tool.execute({"draft_id": "d3", "fact_bindings": {"offence": "theft"}}, self.case))
        self.assertTrue(res.success)
        self.assertEqual(len(self.case.drafts), 1)

    def test_verify_citation_success(self):
        mock_verifier = MagicMock(spec=CitationVerifier)
        mock_verifier.verify.return_value = CitationResult(
            citation_id="1", exists=True, integrity_ok=True,
            jurisdiction_match=True, effective_period_valid=True, errors=()
        )

        tool = VerifyCitationTool(mock_verifier)
        res = asyncio.run(tool.execute({"statute": "BNS", "section": "302"}, self.case))
        self.assertTrue(res.success)
        self.assertIn("verified successfully", res.output)

    def test_verify_citation_failure(self):
        mock_verifier = MagicMock(spec=CitationVerifier)
        mock_verifier.verify.return_value = CitationResult(
            citation_id="1", exists=False, integrity_ok=False,
            jurisdiction_match=False, effective_period_valid=False,
            errors=("Section not found",)
        )

        tool = VerifyCitationTool(mock_verifier)
        res = asyncio.run(tool.execute({"statute": "BNS", "section": "302"}, self.case))
        self.assertFalse(res.success)
        self.assertIn("Section not found", res.error_message)

    def test_terminate(self):
        tool = TerminateTool()
        res = asyncio.run(tool.execute({"resolution": "Final Notice drafted"}, self.case))
        self.assertTrue(res.success)
        self.assertIn("Final Notice drafted", res.output)

if __name__ == "__main__":
    unittest.main()
