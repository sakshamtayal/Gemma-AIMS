"""API endpoint tests — mock Workflow only, exercise real FastAPI."""

import unittest
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient

# Prevent real orchestrator init during test startup
import packages.api.main as api_main
api_main._orchestrator = MagicMock()  # dummy to prevent lifespan crash

from packages.api.main import app


class TestAPIEndpoints(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def setUp(self):
        patcher = patch("packages.api.routers.cases._orch")
        self.mock_orch = patcher.start()
        self.addCleanup(patcher.stop)
        # Mock needs _conn with real sqlite3.Connection for UnitOfWork
        import sqlite3
        self.mock_orch.return_value._conn = sqlite3.connect(":memory:", check_same_thread=False)

    # ── GET / ────────────────────────────────────────────────────────────

    def test_root_returns_healthy(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)

    # ── GET /health ──────────────────────────────────────────────────────

    def test_health_returns_ok(self):
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)

    # ── POST /cases ─────────────────────────────────────────────────────

    def test_create_case_returns_201(self):
        self.mock_orch.return_value.process = _async_return(
            _agent_response("c1", "completed", "Case created")
        )
        resp = self.client.post("/cases", json={
            "title": "Eviction Case", "description": "I was evicted"
        })
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.json()["id"], "c1")

    def test_create_case_empty_input_rejected(self):
        resp = self.client.post("/cases", json={"title": "", "description": ""})
        self.assertEqual(resp.status_code, 422)

    # ── GET /cases (list) ───────────────────────────────────────────────

    def test_list_cases_returns_empty(self):
        self.mock_orch.return_value.case_repo.list_by_owner.return_value = []
        resp = self.client.get("/cases")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), [])

    # ── GET /cases/{id} ────────────────────────────────────────────────

    def test_get_case_returns_200(self):
        from packages.domain import Case
        from packages.domain.value_objects import Jurisdiction, RetentionState
        c = Case(id="c1", owner="u", jurisdiction=Jurisdiction.IN_DL,
                 language="en", retention_state=RetentionState.STANDARD_3YR)
        self.mock_orch.return_value.case_repo.get.return_value = c
        resp = self.client.get("/cases/c1")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["id"], "c1")

    def test_get_case_not_found_returns_404(self):
        self.mock_orch.return_value.case_repo.get.return_value = None
        resp = self.client.get("/cases/ghost")
        self.assertEqual(resp.status_code, 404)

    # ── POST /cases/{id}/research ────────────────────────────────────────

    def test_research_returns_authorities(self):
        self.mock_orch.return_value.process = _async_return(
            _agent_response("c1", "completed", "Found laws",
                            history=[_action("search_laws")])
        )
        resp = self.client.post("/cases/c1/research", json={"query": "tenant rights"})
        self.assertEqual(resp.status_code, 200)
        self.assertIn("search_laws", resp.json()["authorities"])

    # ── POST /cases/{id}/draft ───────────────────────────────────────────

    def test_draft_returns_content(self):
        self.mock_orch.return_value.process = _async_return(
            _agent_response("c1", "completed", "LEGAL NOTICE: ...")
        )
        resp = self.client.post("/cases/c1/draft", json={
            "draft_type": "legal_notice", "instructions": "eviction"
        })
        self.assertEqual(resp.status_code, 200)
        self.assertIn("LEGAL NOTICE", resp.json()["draft_content"])

    # ── POST /cases/{id}/verify ──────────────────────────────────────────

    def test_verify_returns_ok(self):
        self.mock_orch.return_value.process = _async_return(
            _agent_response("c1", "completed", "Verified")
        )
        resp = self.client.post("/cases/c1/verify")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "completed")

    # ── GET /cases/{id}/trust-report ────────────────────────────────────

    def test_trust_report_returns_200(self):
        from packages.domain import Case, TrustReport
        from packages.domain.value_objects import Jurisdiction, RetentionState, RiskLevel
        from datetime import datetime, timezone
        report = TrustReport(
            id="tr1", coverage="3/3 citations verified",
            freshness=datetime.now(timezone.utc),
            fact_completeness="supported", privacy="clean",
            risk=RiskLevel.ROUTINE, limitations=("none",),
        )
        c = Case(id="c1", owner="u", jurisdiction=Jurisdiction.IN_DL,
                 language="en", retention_state=RetentionState.STANDARD_3YR,
                 _trust_reports=(report,), _facts=(), _evidence=(),
                 _drafts=(), _delegation_grants=(), _issues=(),
                 _strategies=(), _timeline=(), _goals=(),
                 _domain_events=(), _audit_trail=())
        self.mock_orch.return_value.case_repo.get.return_value = c
        resp = self.client.get("/cases/c1/trust-report")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["risk_level"], "routine")

    def test_trust_report_not_found(self):
        from packages.domain import Case
        from packages.domain.value_objects import Jurisdiction, RetentionState
        c = Case(id="c1", owner="u", jurisdiction=Jurisdiction.IN_DL,
                 language="en", retention_state=RetentionState.STANDARD_3YR,
                 _trust_reports=(), _facts=(), _evidence=(),
                 _drafts=(), _delegation_grants=(), _issues=(),
                 _strategies=(), _timeline=(), _goals=(),
                 _domain_events=(), _audit_trail=())
        self.mock_orch.return_value.case_repo.get.return_value = c
        resp = self.client.get("/cases/c1/trust-report")
        self.assertEqual(resp.status_code, 404)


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

def _action(tool_name):
    from packages.workflow.loop_detector import AgentAction
    return AgentAction(tool_name=tool_name, parameters={}, thought="")


if __name__ == "__main__":
    unittest.main()
