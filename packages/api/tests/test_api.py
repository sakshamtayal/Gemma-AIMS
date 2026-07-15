"""API endpoint tests — mock Workflow only, exercise real FastAPI."""

import unittest
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient

from packages.api.main import app, init_orchestrator


class TestAPIEndpoints(unittest.TestCase):
    """Integration tests for all 8 API endpoints."""

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def setUp(self):
        # Reset orchestrator for each test
        import packages.api.main as m
        m._orchestrator = None

    # ── GET / ────────────────────────────────────────────────────────────

    def test_root_returns_healthy(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "healthy")

    # ── GET /health ──────────────────────────────────────────────────────

    def test_health_returns_ok(self):
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "healthy")

    # ── POST /cases ─────────────────────────────────────────────────────

    @patch("packages.api.routers.cases._orch")
    def test_create_case_returns_201(self, mock_orch):
        mock_orch.return_value.process = _async_return(
            _agent_response("c1", "completed", "Case created")
        )
        resp = self.client.post("/cases", json={"user_input": "I was evicted"})
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.json()["case_id"], "c1")

    @patch("packages.api.routers.cases._orch")
    def test_create_case_empty_input_rejected(self, mock_orch):
        resp = self.client.post("/cases", json={"user_input": ""})
        self.assertEqual(resp.status_code, 422)

    # ── GET /cases/{id} ────────────────────────────────────────────────

    @patch("packages.api.routers.cases._orch")
    def test_get_case_returns_200(self, mock_orch):
        from packages.domain import Case
        from packages.domain.value_objects import Jurisdiction, RetentionState
        from packages.domain.lifecycle import CaseState
        c = Case(id="c1", owner="u", jurisdiction=Jurisdiction.IN_DL,
                 language="en", retention_state=RetentionState.STANDARD_3YR)
        mock_orch.return_value.case_repo.get.return_value = c
        resp = self.client.get("/cases/c1")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["case_id"], "c1")

    @patch("packages.api.routers.cases._orch")
    def test_get_case_not_found_returns_404(self, mock_orch):
        mock_orch.return_value.case_repo.get.return_value = None
        resp = self.client.get("/cases/ghost")
        self.assertEqual(resp.status_code, 404)

    # ── POST /cases/{id}/research ────────────────────────────────────────

    @patch("packages.api.routers.cases._orch")
    def test_research_returns_authorities(self, mock_orch):
        mock_orch.return_value.process = _async_return(
            _agent_response("c1", "completed", "Found laws",
                            history=[_action("search_laws")])
        )
        resp = self.client.post("/cases/c1/research", json={"query": "tenant rights"})
        self.assertEqual(resp.status_code, 200)
        self.assertIn("search_laws", resp.json()["authorities"])

    # ── POST /cases/{id}/draft ───────────────────────────────────────────

    @patch("packages.api.routers.cases._orch")
    def test_draft_returns_content(self, mock_orch):
        mock_orch.return_value.process = _async_return(
            _agent_response("c1", "completed", "LEGAL NOTICE: ...")
        )
        resp = self.client.post("/cases/c1/draft", json={
            "draft_type": "legal_notice", "instructions": "eviction"
        })
        self.assertEqual(resp.status_code, 200)
        self.assertIn("LEGAL NOTICE", resp.json()["draft_content"])

    # ── POST /cases/{id}/verify ──────────────────────────────────────────

    @patch("packages.api.routers.cases._orch")
    def test_verify_returns_ok(self, mock_orch):
        mock_orch.return_value.process = _async_return(
            _agent_response("c1", "completed", "Verified")
        )
        resp = self.client.post("/cases/c1/verify")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "completed")

    # ── GET /cases/{id}/trust-report ────────────────────────────────────

    @patch("packages.api.routers.cases._orch")
    def test_trust_report_returns_200(self, mock_orch):
        from packages.domain import Case, TrustReport
        from packages.domain.value_objects import Jurisdiction, RetentionState, RiskLevel
        from datetime import datetime, timezone
        report = TrustReport(
            id="tr1", coverage="3/3 citations verified",
            freshness=datetime.now(timezone.utc),
            fact_completeness="supported",
            privacy="clean", risk=RiskLevel.ROUTINE,
            limitations=("none",),
        )
        c = Case(id="c1", owner="u", jurisdiction=Jurisdiction.IN_DL,
                 language="en", retention_state=RetentionState.STANDARD_3YR,
                 _trust_reports=(report,), _facts=(), _evidence=(),
                 _drafts=(), _delegation_grants=(), _issues=(),
                 _strategies=(), _timeline=(), _goals=(),
                 _domain_events=(), _audit_trail=())
        mock_orch.return_value.case_repo.get.return_value = c
        resp = self.client.get("/cases/c1/trust-report")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["risk_level"], "routine")

    @patch("packages.api.routers.cases._orch")
    def test_trust_report_not_found(self, mock_orch):
        from packages.domain import Case
        from packages.domain.value_objects import Jurisdiction, RetentionState
        c = Case(id="c1", owner="u", jurisdiction=Jurisdiction.IN_DL,
                 language="en", retention_state=RetentionState.STANDARD_3YR,
                 _trust_reports=(), _facts=(), _evidence=(),
                 _drafts=(), _delegation_grants=(), _issues=(),
                 _strategies=(), _timeline=(), _goals=(),
                 _domain_events=(), _audit_trail=())
        mock_orch.return_value.case_repo.get.return_value = c
        resp = self.client.get("/cases/c1/trust-report")
        self.assertEqual(resp.status_code, 404)

    # ── 503 when orchestrator not initialized ────────────────────────────

    def test_orchestrator_not_initialized_returns_503(self):
        resp = self.client.post("/cases", json={"user_input": "test"})
        self.assertEqual(resp.status_code, 503)


# ── Test helpers ─────────────────────────────────────────────────────────

def _async_return(value):
    """Make a sync function return an awaitable with the given value."""
    import asyncio
    async def _inner(*args, **kwargs):
        return value
    return _inner


def _agent_response(case_id, status, output, **kw):
    from packages.workflow.orchestrator import AgentResponse
    return AgentResponse(
        case_id=case_id, status=status, final_output=output,
        steps_taken=1, history=kw.pop("history", []),
        errors=kw.pop("errors", []),
    )


def _action(tool_name):
    from packages.workflow.loop_detector import AgentAction
    return AgentAction(tool_name=tool_name, parameters={}, thought="")


if __name__ == "__main__":
    unittest.main()
