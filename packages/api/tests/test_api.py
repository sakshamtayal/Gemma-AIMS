"""API endpoint tests — mock Workflow only, exercise real FastAPI."""

import unittest
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
import sqlite3

import packages.api.main as api_main
api_main._orchestrator = MagicMock()

from packages.api.main import app


class TestAPIEndpoints(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def setUp(self):
        patcher = patch("packages.api.routers.cases._orch")
        self.mock_orch = patcher.start()
        self.addCleanup(patcher.stop)
        self.mock_orch.return_value._conn = sqlite3.connect(":memory:", check_same_thread=False)

    def _make_case(self, cid="c1"):
        from packages.domain import Case
        from packages.domain.value_objects import Jurisdiction, RetentionState
        return Case(id=cid, owner="u", jurisdiction=Jurisdiction.IN,
                    language="en", retention_state=RetentionState.STANDARD_3YR)

    # ── GET / ────────────────────────────────────────────────────────────

    def test_root_ok(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)

    # ── GET /health ──────────────────────────────────────────────────────

    def test_health_ok(self):
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)

    # ── POST /cases ─────────────────────────────────────────────────────

    def test_create_case_201(self):
        self.mock_orch.return_value.process = _async_return(
            _agent_response("c1", "completed", "ok")
        )
        self.mock_orch.return_value.case_repo.get.return_value = self._make_case("c1")
        resp = self.client.post("/cases", json={"title": "Eviction", "description": "desc"})
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.json()["id"], "c1")

    def test_create_case_empty_rejected(self):
        resp = self.client.post("/cases", json={"title": "", "description": ""})
        self.assertEqual(resp.status_code, 422)

    # ── GET /cases ───────────────────────────────────────────────────────

    def test_list_cases_empty(self):
        self.mock_orch.return_value.case_repo.list_by_owner.return_value = []
        resp = self.client.get("/cases")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), [])

    # ── GET /cases/{id} ────────────────────────────────────────────────

    def test_get_case_200(self):
        self.mock_orch.return_value.case_repo.get.return_value = self._make_case("c1")
        resp = self.client.get("/cases/c1")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["id"], "c1")
        self.assertIn("state", resp.json())

    def test_get_case_404(self):
        self.mock_orch.return_value.case_repo.get.return_value = None
        resp = self.client.get("/cases/ghost")
        self.assertEqual(resp.status_code, 404)

    # ── POST /cases/{id}/research ────────────────────────────────────────

    def test_research_ok(self):
        self.mock_orch.return_value.process = _async_return(
            _agent_response("c1", "completed", "ok")
        )
        resp = self.client.post("/cases/c1/research", json={"query": "tenant rights"})
        self.assertEqual(resp.status_code, 200)
        self.assertIn("authorities", resp.json())

    def test_research_no_body_ok(self):
        self.mock_orch.return_value.process = _async_return(
            _agent_response("c1", "completed", "ok")
        )
        resp = self.client.post("/cases/c1/research")
        self.assertEqual(resp.status_code, 200)

    # ── POST /cases/{id}/draft ───────────────────────────────────────────

    def test_draft_200(self):
        self.mock_orch.return_value.process = _async_return(
            _agent_response("c1", "completed", "LEGAL NOTICE")
        )
        self.mock_orch.return_value.case_repo.get.return_value = None
        resp = self.client.post("/cases/c1/draft", json={"draft_type": "legal_notice"})
        self.assertEqual(resp.status_code, 200)
        self.assertIn("draft", resp.json())

    def test_draft_no_body_ok(self):
        self.mock_orch.return_value.process = _async_return(
            _agent_response("c1", "completed", "content")
        )
        self.mock_orch.return_value.case_repo.get.return_value = None
        resp = self.client.post("/cases/c1/draft")
        self.assertEqual(resp.status_code, 200)

    # ── POST /cases/{id}/verify ──────────────────────────────────────────

    def test_verify_200(self):
        self.mock_orch.return_value.process = _async_return(
            _agent_response("c1", "completed", "ok")
        )
        resp = self.client.post("/cases/c1/verify")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("trust_report", resp.json())

    # ── GET /cases/{id}/trust-report ────────────────────────────────────

    def test_trust_report_200(self):
        from packages.domain import TrustReport
        from packages.domain.value_objects import RiskLevel
        from datetime import datetime, timezone
        r = TrustReport(id="tr1", coverage="ok", freshness=datetime.now(timezone.utc),
                        fact_completeness="full", privacy="clean",
                        risk=RiskLevel.ROUTINE, limitations=("none",))
        c = self._make_case("c1")
        object.__setattr__(c, '_trust_reports', (r,))
        self.mock_orch.return_value.case_repo.get.return_value = c
        resp = self.client.get("/cases/c1/trust-report")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["risk_level"], "routine")

    def test_trust_report_none(self):
        c = self._make_case("c1")
        self.mock_orch.return_value.case_repo.get.return_value = c
        resp = self.client.get("/cases/c1/trust-report")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("No trust report", str(resp.json()))


# ── Helpers ──────────────────────────────────────────────────────────────

def _async_return(value):
    import asyncio
    async def _inner(*a, **kw):
        return value
    return _inner

def _agent_response(case_id, status, output, **kw):
    from packages.workflow.orchestrator import AgentResponse
    return AgentResponse(case_id=case_id, status=status, final_output=output,
                         steps_taken=1, history=kw.pop("history", []),
                         errors=kw.pop("errors", []))


if __name__ == "__main__":
    unittest.main()
