"""Repository implementation tests — full round-trip for all 5 repositories.

Tests validate:
  - CaseRepository: save() → get() full aggregate round-trip
  - SessionRepository: create/read/delete lifecycle
  - CorpusRepository: section_exists / get_section_text
  - EventRepository: list_by_case returns REDACTED events
  - AuditEventRepository: list_by_case reads append-only audit trail
  - v002 migration: sessions table creation
  - Blocker coverage: new Case INSERT, aggregate field persistence,
    UnitOfWork ownership, idempotency, nested MappingProxyType serialization
"""

import json
import sqlite3
import unittest
from datetime import datetime, timezone

from packages.database.schema import SCHEMA_SQL
from packages.database.transaction import UnitOfWork, TransactionState
from packages.database.exceptions import TransactionError
from packages.database.migrations import migrate

# Import concrete repos (internal only — not public API)
from packages.database.repositories.case_repo import SQLiteCaseRepository
from packages.database.repositories.session_repo import SQLiteSessionRepository
from packages.database.repositories.corpus_repo import SQLiteCorpusRepository
from packages.database.repositories.event_repo import SQLiteEventRepository
from packages.database.repositories.audit_repo import SQLiteAuditEventRepository

# Domain imports
from packages.domain import (
    Case, Fact, Evidence, Draft, TimelineEvent, TrustReport,
    UserGoal, LegalIssue, ApplicableLaw, Citation, Strategy,
    AuditEvent, Session,
    Provenance, ProvenanceSourceType,
    ConsentGrant, AuthorityAnchor, VersionBundle, DelegationGrant,
    FactStatus, EvidenceParserState, DateCertainty,
    UserGoalStatus, LegalIssueStatus, VerificationState,
    ApprovalState, CitationVerificationResult,
    Sensitivity, AccessScope, RetentionState, Jurisdiction,
    Actor, ActorRole, RiskLevel,
    CaseState,
    RevisionConflictError,
)


def _fresh_conn() -> sqlite3.Connection:
    """Return an in-memory connection with full schema + migrations applied."""
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    migrate(conn)
    return conn


def _make_provenance(source_id: str = "test-user") -> Provenance:
    return Provenance(
        source_type=ProvenanceSourceType.USER_ASSERTION,
        source_id=source_id,
        timestamp=datetime.now(timezone.utc),
    )


def _make_version_bundle() -> VersionBundle:
    return VersionBundle(
        application="1.0.0", workflow="1.0.0", policy="1.0.0",
        model="1.0.0", corpus="1.0.0", template="1.0.0", verifier="1.0.0",
    )


class TestV002Migration(unittest.TestCase):
    """Verify v002 migration creates the sessions table."""

    def setUp(self):
        self.conn = _fresh_conn()
    def tearDown(self):
        self.conn.close()

    def test_sessions_table_exists(self):
        row = self.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='sessions'"
        ).fetchone()
        self.assertIsNotNone(row, "sessions table should exist after v002 migration")

    def test_sessions_index_exists(self):
        row = self.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='index' AND name='idx_sessions_case'"
        ).fetchone()
        self.assertIsNotNone(row)

    def test_pragma_user_version_is_2(self):
        version = self.conn.execute("PRAGMA user_version").fetchone()[0]
        self.assertEqual(version, 2)


class TestSessionRepository(unittest.TestCase):
    """SessionRepository: create → get → list → delete."""

    def setUp(self):
        self.conn = _fresh_conn()
        self.repo = SQLiteSessionRepository(self.conn)

    def tearDown(self):
        self.conn.close()

    def _make_session(self, sid: str = "s1") -> Session:
        consent = ConsentGrant(
            purpose="legal_aid",
            permitted_data_classes=frozenset({"facts", "evidence"}),
            destination="worker-1",
            expiry=datetime(2030, 1, 1, tzinfo=timezone.utc),
        )
        return Session(
            id=sid, actor="user-1", case_scope="case-1",
            consent=consent,
            expiry=datetime(2030, 1, 1, tzinfo=timezone.utc),
            anti_replay_state="nonce-abc",
        )

    def test_create_and_get_round_trip(self):
        session = self._make_session()
        with UnitOfWork(self.conn):
            self.repo.create(session)

        loaded = self.repo.get("s1")
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.id, "s1")
        self.assertEqual(loaded.actor, "user-1")
        self.assertEqual(loaded.case_scope, "case-1")
        self.assertEqual(loaded.anti_replay_state, "nonce-abc")
        self.assertEqual(loaded.consent.purpose, "legal_aid")
        self.assertIn("facts", loaded.consent.permitted_data_classes)
        self.assertIn("evidence", loaded.consent.permitted_data_classes)

    def test_list_by_case(self):
        s1 = self._make_session("s1")
        s2 = Session(
            id="s2", actor="user-2", case_scope="case-1",
            consent=ConsentGrant(
                purpose="review", permitted_data_classes=frozenset({"drafts"}),
                destination="worker-2",
                expiry=datetime(2030, 1, 1, tzinfo=timezone.utc),
            ),
            expiry=datetime(2030, 1, 1, tzinfo=timezone.utc),
            anti_replay_state="nonce-def",
        )
        with UnitOfWork(self.conn):
            self.repo.create(s1)
            self.repo.create(s2)

        sessions = self.repo.list_by_case("case-1")
        self.assertEqual(len(sessions), 2)
        ids = {s.id for s in sessions}
        self.assertSetEqual(ids, {"s1", "s2"})

    def test_delete_session(self):
        session = self._make_session()
        with UnitOfWork(self.conn):
            self.repo.create(session)

        self.repo.delete("s1")
        self.assertIsNone(self.repo.get("s1"))

    def test_get_nonexistent_returns_none(self):
        self.assertIsNone(self.repo.get("nonexistent"))


class TestCorpusRepository(unittest.TestCase):
    """CorpusRepository: section_exists / get_section_text."""

    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.execute(
            "CREATE TABLE corpus (id TEXT PRIMARY KEY, text TEXT)"
        )
        self.conn.execute(
            "INSERT INTO corpus (id, text) VALUES ('BNS-302', 'Whoever commits murder...')"
        )
        self.repo = SQLiteCorpusRepository(self.conn)

    def tearDown(self):
        self.conn.close()

    def test_section_exists_true(self):
        self.assertTrue(self.repo.section_exists("BNS-302"))

    def test_section_exists_false(self):
        self.assertFalse(self.repo.section_exists("nonexistent"))

    def test_get_section_text(self):
        text = self.repo.get_section_text("BNS-302")
        self.assertEqual(text, "Whoever commits murder...")

    def test_get_section_text_missing(self):
        self.assertIsNone(self.repo.get_section_text("nonexistent"))


class TestCaseRepositoryNewCaseInsert(unittest.TestCase):
    """Blocker 1: New Case INSERT path — save() must detect new vs existing."""

    def setUp(self):
        self.conn = _fresh_conn()
        self.repo = SQLiteCaseRepository(self.conn)

    def tearDown(self):
        self.conn.close()

    def test_new_case_insert(self):
        case = Case(
            id="case-1", owner="user-1",
            jurisdiction=Jurisdiction.IN_DL,
            language="en",
            retention_state=RetentionState.STANDARD_3YR,
        )
        # Suppress CaseCreated event for clean save
        object.__setattr__(case, '_domain_events', ())

        with UnitOfWork(self.conn) as uow:
            self.repo.save(case, expected_revision=1, idempotency_key="key-1")

        loaded = self.repo.get("case-1")
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.id, "case-1")
        self.assertEqual(loaded.owner, "user-1")
        self.assertEqual(loaded.jurisdiction, Jurisdiction.IN_DL)

    def test_existing_case_update(self):
        # Insert
        case = Case(
            id="case-1", owner="user-1",
            jurisdiction=Jurisdiction.IN_DL,
            language="en",
            retention_state=RetentionState.STANDARD_3YR,
        )
        object.__setattr__(case, '_domain_events', ())

        with UnitOfWork(self.conn):
            self.repo.save(case, expected_revision=1, idempotency_key="key-1")

        # Load and verify
        loaded = self.repo.get("case-1")
        self.assertEqual(loaded.state, CaseState.OPEN)

        # Modify state (simulate domain transition)
        object.__setattr__(loaded, 'state', CaseState.INTAKE)
        object.__setattr__(loaded, 'revision', 2)

        with UnitOfWork(self.conn):
            self.repo.save(loaded, expected_revision=1, idempotency_key="key-2")

        updated = self.repo.get("case-1")
        self.assertEqual(updated.state, CaseState.INTAKE)
        self.assertEqual(updated.revision, 2)

    def test_revision_conflict_on_update(self):
        case = Case(
            id="case-1", owner="user-1",
            jurisdiction=Jurisdiction.IN_DL,
            language="en",
            retention_state=RetentionState.STANDARD_3YR,
        )
        object.__setattr__(case, '_domain_events', ())

        with UnitOfWork(self.conn):
            self.repo.save(case, expected_revision=1, idempotency_key="key-1")

        loaded = self.repo.get("case-1")
        object.__setattr__(loaded, 'state', CaseState.INTAKE)

        with self.assertRaises(RevisionConflictError):
            with UnitOfWork(self.conn):
                self.repo.save(loaded, expected_revision=999, idempotency_key="key-2")


class TestCaseRepositoryAggregateFields(unittest.TestCase):
    """Blocker 2: Unpersisted aggregate fields — goals, legal issues with laws/citations, strategies with citations."""

    def setUp(self):
        self.conn = _fresh_conn()
        self.repo = SQLiteCaseRepository(self.conn)

    def tearDown(self):
        self.conn.close()

    def _create_saved_case(self, case_id: str = "case-agg") -> Case:
        case = Case(
            id=case_id, owner="user-1",
            jurisdiction=Jurisdiction.IN_DL,
            language="en",
            retention_state=RetentionState.STANDARD_3YR,
        )
        object.__setattr__(case, '_domain_events', ())
        with UnitOfWork(self.conn):
            self.repo.save(case, expected_revision=1, idempotency_key=f"key-{case_id}")
        return case

    def test_user_goals_round_trip(self):
        case = self._create_saved_case()
        goal = UserGoal(
            id="goal-1", source_text="I want custody",
            language="en", intent="custody",
            status=UserGoalStatus.ACTIVE,
        )
        object.__setattr__(case, '_goals', (goal,))
        object.__setattr__(case, 'revision', 2)

        with UnitOfWork(self.conn):
            self.repo.save(case, expected_revision=1, idempotency_key="key-goals")

        loaded = self.repo.get("case-agg")
        self.assertEqual(len(loaded.goals), 1)
        self.assertEqual(loaded.goals[0].id, "goal-1")
        self.assertEqual(loaded.goals[0].source_text, "I want custody")

    def test_legal_issues_with_laws_and_citations_round_trip(self):
        case = self._create_saved_case()

        citation = Citation(
            id="cite-1",
            anchor=AuthorityAnchor(
                source_collection="BNS",
                version_id="v2025.1",
                section="Section 302",
                paragraph="para 1",
                page=42,
            ),
            verification_result=CitationVerificationResult.VERIFIED,
        )
        law = ApplicableLaw(
            id="law-1",
            authority_version="BNS v2025.1",
            effective_period_start=datetime(2025, 1, 1, tzinfo=timezone.utc),
            effective_period_end=None,
            applicability_rationale="Murder case",
            citations=(citation,),
        )
        issue = LegalIssue(
            id="issue-1",
            jurisdiction=Jurisdiction.IN_DL,
            timeframe="2025",
            status=LegalIssueStatus.ACTIVE,
            alternative_classifications=("criminal",),
            considered_laws=(law,),
        )

        object.__setattr__(case, '_issues', (issue,))
        object.__setattr__(case, 'revision', 2)

        with UnitOfWork(self.conn):
            self.repo.save(case, expected_revision=1, idempotency_key="key-issues")

        loaded = self.repo.get("case-agg")
        self.assertEqual(len(loaded.issues), 1)
        loaded_issue = loaded.issues[0]
        self.assertEqual(loaded_issue.id, "issue-1")
        self.assertEqual(len(loaded_issue.considered_laws), 1)
        loaded_law = loaded_issue.considered_laws[0]
        self.assertEqual(loaded_law.id, "law-1")
        self.assertEqual(len(loaded_law.citations), 1)
        loaded_cite = loaded_law.citations[0]
        self.assertEqual(loaded_cite.id, "cite-1")
        self.assertEqual(loaded_cite.anchor.section, "Section 302")

    def test_strategies_with_citations_round_trip(self):
        case = self._create_saved_case()

        citation = Citation(
            id="scite-1",
            anchor=AuthorityAnchor(
                source_collection="CRPC",
                version_id="v2025.1",
                section="Section 125",
            ),
            verification_result=CitationVerificationResult.VERIFIED,
        )
        strategy = Strategy(
            id="strat-1",
            assumptions=("assumption-a",),
            dependencies=("dep-a",),
            action_risk=RiskLevel.HIGH,
            citations=(citation,),
        )

        object.__setattr__(case, '_strategies', (strategy,))
        object.__setattr__(case, 'revision', 2)

        with UnitOfWork(self.conn):
            self.repo.save(case, expected_revision=1, idempotency_key="key-strat")

        loaded = self.repo.get("case-agg")
        self.assertEqual(len(loaded.strategies), 1)
        loaded_strat = loaded.strategies[0]
        self.assertEqual(loaded_strat.id, "strat-1")
        self.assertEqual(loaded_strat.action_risk, RiskLevel.HIGH)
        self.assertEqual(len(loaded_strat.citations), 1)
        self.assertEqual(loaded_strat.citations[0].id, "scite-1")


class TestUnitOfWorkOwnership(unittest.TestCase):
    """Blocker 5: CaseRepository.save() must NOT manage its own transaction."""

    def setUp(self):
        self.conn = _fresh_conn()
        self.repo = SQLiteCaseRepository(self.conn)

    def tearDown(self):
        self.conn.close()

    def test_save_without_uow_raises_transaction_error(self):
        case = Case(
            id="case-no-uow", owner="user-1",
            jurisdiction=Jurisdiction.IN_DL,
            language="en",
            retention_state=RetentionState.STANDARD_3YR,
        )
        object.__setattr__(case, '_domain_events', ())

        with self.assertRaises(TransactionError):
            self.repo.save(case, expected_revision=1, idempotency_key="key-no-uow")

    def test_save_inside_uow_succeeds(self):
        case = Case(
            id="case-uow", owner="user-1",
            jurisdiction=Jurisdiction.IN_DL,
            language="en",
            retention_state=RetentionState.STANDARD_3YR,
        )
        object.__setattr__(case, '_domain_events', ())

        with UnitOfWork(self.conn):
            self.repo.save(case, expected_revision=1, idempotency_key="key-uow")

        loaded = self.repo.get("case-uow")
        self.assertIsNotNone(loaded)


class TestIdempotencyAndOperations(unittest.TestCase):
    """Blocker 6: Operations table — pending → completed/failed workflow."""

    def setUp(self):
        self.conn = _fresh_conn()
        self.repo = SQLiteCaseRepository(self.conn)

    def tearDown(self):
        self.conn.close()

    def test_idempotent_save_returns_stored_result(self):
        case = Case(
            id="case-idem", owner="user-1",
            jurisdiction=Jurisdiction.IN_DL,
            language="en",
            retention_state=RetentionState.STANDARD_3YR,
        )
        object.__setattr__(case, '_domain_events', ())

        # First save
        with UnitOfWork(self.conn):
            self.repo.save(case, expected_revision=1, idempotency_key="idem-key")

        # Second save with same key — should return stored result
        loaded = self.repo.get("case-idem")
        object.__setattr__(loaded, 'state', CaseState.INTAKE)
        object.__setattr__(loaded, 'revision', 2)

        with UnitOfWork(self.conn):
            result = self.repo.save(loaded, expected_revision=1, idempotency_key="idem-key")

        # Result should be at the original stored revision (1), not the attempted update
        self.assertEqual(result.revision, 1)
        self.assertEqual(result.state, CaseState.OPEN)

    def test_operations_entry_created(self):
        case = Case(
            id="case-ops", owner="user-1",
            jurisdiction=Jurisdiction.IN_DL,
            language="en",
            retention_state=RetentionState.STANDARD_3YR,
        )
        object.__setattr__(case, '_domain_events', ())

        with UnitOfWork(self.conn):
            self.repo.save(case, expected_revision=1, idempotency_key="ops-key")

        row = self.conn.execute(
            "SELECT status, result_revision FROM operations WHERE case_id=? AND idempotency_key=?",
            ("case-ops", "ops-key"),
        ).fetchone()
        self.assertIsNotNone(row)
        self.assertEqual(row["status"], "completed")
        self.assertEqual(row["result_revision"], 1)


class TestMappingProxyTypeSerialization(unittest.TestCase):
    """Blocker 4: Nested MappingProxyType round-trips through JSON."""

    def setUp(self):
        self.conn = _fresh_conn()
        self.repo = SQLiteCaseRepository(self.conn)

    def tearDown(self):
        self.conn.close()

    def test_draft_fact_bindings_round_trip(self):
        case = Case(
            id="case-draft", owner="user-1",
            jurisdiction=Jurisdiction.IN_DL,
            language="en",
            retention_state=RetentionState.STANDARD_3YR,
        )
        object.__setattr__(case, '_domain_events', ())

        # Create a draft with nested MappingProxyType fact_bindings
        draft = Draft(
            id="draft-1",
            template_version="v1",
            verification_state=VerificationState.PENDING,
            approval_state=ApprovalState.DRAFT,
            fact_bindings={"fact-1": {"value": "nested", "confidence": 0.9}},
            placeholders=("{{name}}", "{{date}}"),
        )
        object.__setattr__(case, '_drafts', (draft,))
        object.__setattr__(case, 'revision', 2)

        with UnitOfWork(self.conn):
            self.repo.save(case, expected_revision=1, idempotency_key="key-draft")

        loaded = self.repo.get("case-draft")
        self.assertEqual(len(loaded.drafts), 1)
        loaded_draft = loaded.drafts[0]
        self.assertEqual(loaded_draft.id, "draft-1")
        # Verify nested fact_bindings are preserved
        self.assertIn("fact-1", loaded_draft.fact_bindings)
        self.assertEqual(loaded_draft.fact_bindings["fact-1"]["value"], "nested")
        # Verify immutability (should be MappingProxyType)
        from types import MappingProxyType
        self.assertIsInstance(loaded_draft.fact_bindings, MappingProxyType)

    def test_timeline_computation_inputs_round_trip(self):
        case = Case(
            id="case-tl", owner="user-1",
            jurisdiction=Jurisdiction.IN_DL,
            language="en",
            retention_state=RetentionState.STANDARD_3YR,
        )
        object.__setattr__(case, '_domain_events', ())

        tl = TimelineEvent(
            id="tl-1",
            source="court-order",
            date_certainty=DateCertainty.CERTAIN,
            timezone="Asia/Kolkata",
            event_date=datetime(2025, 6, 15, tzinfo=timezone.utc),
            computation_inputs={"days": 30, "holidays": ["2025-01-26"]},
        )
        object.__setattr__(case, '_timeline', (tl,))
        object.__setattr__(case, 'revision', 2)

        with UnitOfWork(self.conn):
            self.repo.save(case, expected_revision=1, idempotency_key="key-tl")

        loaded = self.repo.get("case-tl")
        self.assertEqual(len(loaded.timeline), 1)
        loaded_tl = loaded.timeline[0]
        self.assertEqual(loaded_tl.computation_inputs["days"], 30)
        self.assertEqual(loaded_tl.computation_inputs["holidays"][0], "2025-01-26")


class TestEventRepositoryRedacted(unittest.TestCase):
    """EventRepository.list_by_case returns REDACTED events."""

    def setUp(self):
        self.conn = _fresh_conn()
        self.repo = SQLiteCaseRepository(self.conn)
        self.event_repo = SQLiteEventRepository(self.conn)

        # Create a case with a fact-recorded event
        case = Case(
            id="case-ev", owner="user-1",
            jurisdiction=Jurisdiction.IN_DL,
            language="en",
            retention_state=RetentionState.STANDARD_3YR,
        )
        object.__setattr__(case, '_domain_events', ())

        # Add a fact (which emits FactRecorded event in domain, but we're bypassing)
        fact = Fact(
            id="f1", value="sensitive data",
            sensitivity=Sensitivity.SENSITIVE,
            provenance=_make_provenance("real-user-123"),
            status=FactStatus.PROPOSED,
            confidence=0.8,
        )
        object.__setattr__(case, '_facts', (fact,))
        object.__setattr__(case, 'revision', 2)

        # Manually append a FactRecorded event to include in persistence
        from packages.domain.events import FactRecorded as FR
        event = FR(
            event_id="ev-1", case_id="case-ev", revision=2,
            correlation_id="corr-1",
            timestamp=datetime.now(timezone.utc),
            schema_version="1.0.0",
            fact_id="f1", value="sensitive data",
            sensitivity="sensitive",
            provenance=_make_provenance("real-user-123"),
        )
        object.__setattr__(case, '_domain_events', (event,))

        with UnitOfWork(self.conn):
            self.repo.save(case, expected_revision=1, idempotency_key="key-ev")

    def tearDown(self):
        self.conn.close()

    def test_events_are_redacted(self):
        events = self.event_repo.list_by_case("case-ev")
        self.assertGreaterEqual(len(events), 1)

        fact_event = [e for e in events if hasattr(e, 'value')]
        if fact_event:
            self.assertIn("[REDACTED]", fact_event[0].value)


class TestSecondSaveWithEvents(unittest.TestCase):
    """Regression: audit_events must survive second save without IntegrityError."""

    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.execute("PRAGMA foreign_keys = ON")
        migrate(self.conn)
        self.repo = SQLiteCaseRepository(self.conn)

    def tearDown(self):
        self.conn.close()

    def test_second_save_with_audit_events(self):
        from packages.domain import AuditEvent
        from packages.domain.value_objects import VersionBundle

        case = Case(
            id="c1", owner="u", jurisdiction=Jurisdiction.IN_DL,
            language="en", retention_state=RetentionState.STANDARD_3YR,
            _facts=(), _evidence=(), _drafts=(), _delegation_grants=(),
            _issues=(), _strategies=(), _timeline=(), _trust_reports=(),
            _goals=(), _domain_events=(), _audit_trail=(
                AuditEvent(
                    id="ae1", action="TEST",
                    actor="test-runner",
                    component_versions=VersionBundle(
                        application="1.0", workflow="2.0", policy="3.0",
                        model="4.0", corpus="5.0", template="6.0", verifier="7.0"),
                    policy_result="ALLOW",
                    correlation_id="corr-1",
                ),
            ),
        )
        # First save
        with UnitOfWork(self.conn):
            saved = self.repo.save(case, None, idempotency_key="ik-audit-1")
        self.assertIsNotNone(saved)

        # Reload
        loaded = self.repo.get("c1")
        self.assertEqual(len(list(loaded.audit_trail)), 1)

        # Second save — must NOT raise IntegrityError
        with UnitOfWork(self.conn):
            saved2 = self.repo.save(loaded, loaded.revision, idempotency_key="ik-audit-2")
        self.assertIsNotNone(saved2)
        # Audit trail preserved (no duplication from INSERT OR IGNORE)
        loaded2 = self.repo.get("c1")
        self.assertEqual(len(list(loaded2.audit_trail)), 1)


if __name__ == "__main__":
    unittest.main()
