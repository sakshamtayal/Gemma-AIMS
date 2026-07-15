"""Schema contract tests for the NyayaBot offline-first database.

These tests verify that SCHEMA_SQL produces a correct, constraint-enforcing
SQLite database.  They run against :memory: databases — no filesystem state.

Architecture invariants tested:
  - ON DELETE RESTRICT: SQL DELETE on cases is BLOCKED (tombstone architecture)
  - CHECK constraints: every enum column rejects disallowed values
  - JSON validation: json_valid() guards on TEXT-as-JSON columns
  - FOREIGN KEY enforcement: orphaned child rows raise IntegrityError
  - Index coverage: common query patterns are indexed
  - fact_corrections: traceable fact correction lineage
"""

import sqlite3
import unittest
from packages.database import schema


def _fresh_conn() -> sqlite3.Connection:
    """Return an in-memory connection with schema loaded and FK enforcement ON."""
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.executescript(schema.SCHEMA_SQL)
    return conn


class TestSchemaInfrastructure(unittest.TestCase):
    """Task 1: SCHEMA_SQL exists and is non-trivial."""

    def test_schema_sql_defined(self):
        self.assertIsNotNone(schema.SCHEMA_SQL)
        self.assertIn("CREATE TABLE", schema.SCHEMA_SQL)


class TestTableExistence(unittest.TestCase):
    """All 13 domain tables + schema_version must exist."""

    ALL_TABLES = {
        "schema_migrations",
        "cases", "facts", "fact_corrections", "evidence", "drafts", "delegation_grants",
        "case_events", "audit_events", "operations",
        "legal_issues", "applicable_laws", "citations",
        "strategies", "strategy_citations", "timeline_events", "trust_reports",
        "user_goals",
    }

    def setUp(self):
        self.conn = _fresh_conn()

    def tearDown(self):
        self.conn.close()

    def test_all_tables_exist(self):
        rows = self.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
        actual = {r[0] for r in rows}
        missing = self.ALL_TABLES - actual
        self.assertSetEqual(missing, set(), f"Missing tables: {missing}")


class TestCasesTable(unittest.TestCase):
    """Task 2: Cases table columns and CHECK constraints."""

    def setUp(self):
        self.conn = _fresh_conn()

    def tearDown(self):
        self.conn.close()

    def test_cases_table_has_all_columns(self):
        cursor = self.conn.execute("PRAGMA table_info(cases)")
        columns = {row[1] for row in cursor.fetchall()}
        expected = {"id", "owner", "jurisdiction", "language",
                    "retention_state", "state", "revision",
                    "created_at", "updated_at", "is_deleted"}
        self.assertEqual(columns, expected)

    def test_cases_rejects_invalid_state(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO cases (id, owner, jurisdiction, language, "
                "retention_state, state, created_at, updated_at) "
                "VALUES ('c1', 'user', 'IN-DL', 'en', 'standard_3yr', "
                "'invalid_state', '2026-07-15', '2026-07-15')"
            )

    def test_cases_rejects_invalid_jurisdiction(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO cases (id, owner, jurisdiction, language, "
                "retention_state, state, created_at, updated_at) "
                "VALUES ('c1', 'user', 'FR', 'en', 'standard_3yr', "
                "'Open', '2026-07-15', '2026-07-15')"
            )

    def test_cases_rejects_invalid_retention_state(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO cases (id, owner, jurisdiction, language, "
                "retention_state, state, created_at, updated_at) "
                "VALUES ('c1', 'user', 'IN-DL', 'en', 'bogus', "
                "'Open', '2026-07-15', '2026-07-15')"
            )

    def test_cases_accepts_all_valid_states(self):
        valid_states = ['Open', 'Intake', 'Researching', 'Planning', 'Drafting', 'Review', 'Closed', 'Escalated', 'Archived']
        for i, state in enumerate(valid_states):
            self.conn.execute(
                "INSERT INTO cases (id, owner, jurisdiction, language, "
                "retention_state, state, created_at, updated_at) "
                "VALUES (?, 'user', 'IN-DL', 'en', 'standard_3yr', ?, "
                "'2026-07-15', '2026-07-15')",
                (f"c-{i}", state)
            )


class TestFactsTable(unittest.TestCase):
    """Task 3: Facts table — columns, CHECK enums, JSON, superseded_by_id."""

    def setUp(self):
        self.conn = _fresh_conn()
        self.conn.execute(
            "INSERT INTO cases (id, owner, jurisdiction, language, "
            "retention_state, state, created_at, updated_at) "
            "VALUES ('c1', 'user', 'IN-DL', 'en', 'standard_3yr', "
            "'Open', '2026-07-15', '2026-07-15')"
        )

    def tearDown(self):
        self.conn.close()

    def test_facts_table_has_all_columns(self):
        cursor = self.conn.execute("PRAGMA table_info(facts)")
        columns = {row[1] for row in cursor.fetchall()}
        expected = {"id", "case_id", "value", "sensitivity", "provenance",
                    "status", "confidence", "created_at"}
        self.assertEqual(columns, expected)

    def test_facts_rejects_invalid_sensitivity(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO facts (id, case_id, value, sensitivity, provenance, "
                "status, confidence, created_at) "
                "VALUES ('f1', 'c1', 'val', 'bad_sensitivity', '{}', "
                "'proposed', 0.9, '2026-07-15')"
            )

    def test_facts_rejects_invalid_status(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO facts (id, case_id, value, sensitivity, provenance, "
                "status, confidence, created_at) "
                "VALUES ('f1', 'c1', 'val', 'standard', '{}', "
                "'bad_status', 0.9, '2026-07-15')"
            )

    def test_facts_rejects_confidence_out_of_bounds(self):
        for bad_conf in [1.5, -0.1]:
            with self.subTest(confidence=bad_conf):
                with self.assertRaises(sqlite3.IntegrityError):
                    self.conn.execute(
                        "INSERT INTO facts (id, case_id, value, sensitivity, "
                        "provenance, status, confidence, created_at) "
                        "VALUES ('f1', 'c1', 'val', 'standard', '{}', "
                        "'proposed', ?, '2026-07-15')", (bad_conf,)
                    )

    def test_facts_accepts_valid_json_provenance(self):
        self.conn.execute(
            "INSERT INTO facts (id, case_id, value, sensitivity, provenance, "
            "status, confidence, created_at) "
            "VALUES ('f1', 'c1', 'val', 'standard', "
            "'{\"source_type\":\"model\",\"source_id\":\"gemma\"}', "
            "'proposed', 0.9, '2026-07-15')"
        )

    def test_facts_rejects_invalid_json_provenance(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO facts (id, case_id, value, sensitivity, provenance, "
                "status, confidence, created_at) "
                "VALUES ('f1', 'c1', 'val', 'standard', 'not-json', "
                "'proposed', 0.9, '2026-07-15')"
            )

    def test_fact_corrections_lineage_and_constraints(self):
        """Correction lineage: fact-2 corrects fact-1 via fact_corrections table."""
        # 1. Insert two facts
        self.conn.execute(
            "INSERT INTO facts (id, case_id, value, sensitivity, provenance, "
            "status, confidence, created_at) "
            "VALUES ('fact-1', 'c1', 'old', 'standard', '{}', "
            "'corrected', 0.5, '2026-07-15')"
        )
        self.conn.execute(
            "INSERT INTO facts (id, case_id, value, sensitivity, provenance, "
            "status, confidence, created_at) "
            "VALUES ('fact-2', 'c1', 'new', 'standard', '{}', "
            "'confirmed', 1.0, '2026-07-15')"
        )

        # 2. Insert correction record
        self.conn.execute(
            "INSERT INTO fact_corrections (case_id, fact_id, corrected_fact_id, created_at) "
            "VALUES ('c1', 'fact-2', 'fact-1', '2026-07-15')"
        )

        # 3. Query lineage
        row = self.conn.execute(
            "SELECT corrected_fact_id FROM fact_corrections WHERE fact_id='fact-2'"
        ).fetchone()
        self.assertEqual(row[0], "fact-1")

        # 4. Verify foreign key constraint (non-existent fact_id)
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO fact_corrections (case_id, fact_id, corrected_fact_id, created_at) "
                "VALUES ('c1', 'nonexistent', 'fact-1', '2026-07-15')"
            )

        # 5. Verify foreign key constraint (non-existent corrected_fact_id)
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO fact_corrections (case_id, fact_id, corrected_fact_id, created_at) "
                "VALUES ('c1', 'fact-2', 'nonexistent', '2026-07-15')"
            )

        # 6. Verify self-correction block (CHECK constraint)
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO fact_corrections (case_id, fact_id, corrected_fact_id, created_at) "
                "VALUES ('c1', 'fact-2', 'fact-2', '2026-07-15')"
            )

        # 7. Verify ON DELETE RESTRICT on facts
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("DELETE FROM facts WHERE id='fact-1'")


class TestEvidenceTable(unittest.TestCase):
    """Task 3: Evidence table CHECK constraints."""

    def setUp(self):
        self.conn = _fresh_conn()
        self.conn.execute(
            "INSERT INTO cases (id, owner, jurisdiction, language, "
            "retention_state, state, created_at, updated_at) "
            "VALUES ('c1', 'user', 'IN-DL', 'en', 'standard_3yr', "
            "'Open', '2026-07-15', '2026-07-15')"
        )

    def tearDown(self):
        self.conn.close()

    def test_evidence_rejects_invalid_access_scope(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO evidence (id, case_id, integrity_hash, origin, "
                "access_scope, parser_state, created_at) "
                "VALUES ('e1', 'c1', 'sha256:abc', 'user', 'bad_scope', "
                "'pending', '2026-07-15')"
            )

    def test_evidence_rejects_invalid_parser_state(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO evidence (id, case_id, integrity_hash, origin, "
                "access_scope, parser_state, created_at) "
                "VALUES ('e1', 'c1', 'sha256:abc', 'user', 'case_private', "
                "'bad_state', '2026-07-15')"
            )


class TestDraftsTable(unittest.TestCase):
    """Task 3: Drafts table CHECK + JSON."""

    def setUp(self):
        self.conn = _fresh_conn()
        self.conn.execute(
            "INSERT INTO cases (id, owner, jurisdiction, language, "
            "retention_state, state, created_at, updated_at) "
            "VALUES ('c1', 'user', 'IN-DL', 'en', 'standard_3yr', "
            "'Open', '2026-07-15', '2026-07-15')"
        )

    def tearDown(self):
        self.conn.close()

    def test_drafts_rejects_invalid_verification_state(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO drafts (id, case_id, template_version, "
                "verification_state, approval_state, fact_bindings, "
                "placeholders, created_at) "
                "VALUES ('d1', 'c1', 'v1', 'invalid', 'draft', '{}', '[]', '2026-07-15')"
            )

    def test_drafts_rejects_invalid_approval_state(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO drafts (id, case_id, template_version, "
                "verification_state, approval_state, fact_bindings, "
                "placeholders, created_at) "
                "VALUES ('d1', 'c1', 'v1', 'pending', 'invalid', '{}', '[]', '2026-07-15')"
            )

    def test_drafts_rejects_invalid_json_fact_bindings(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO drafts (id, case_id, template_version, "
                "verification_state, approval_state, fact_bindings, "
                "placeholders, created_at) "
                "VALUES ('d1', 'c1', 'v1', 'pending', 'draft', 'not-json', '[]', '2026-07-15')"
            )


class TestCaseEventsTable(unittest.TestCase):
    """Task 4: Case events — append-only, JSON payload, schema version, payload digest."""

    def setUp(self):
        self.conn = _fresh_conn()
        self.conn.execute(
            "INSERT INTO cases (id, owner, jurisdiction, language, "
            "retention_state, state, created_at, updated_at) "
            "VALUES ('c1', 'user', 'IN-DL', 'en', 'standard_3yr', "
            "'Open', '2026-07-15', '2026-07-15')"
        )

    def tearDown(self):
        self.conn.close()

    def test_case_events_table_has_all_columns(self):
        cursor = self.conn.execute("PRAGMA table_info(case_events)")
        columns = {row[1] for row in cursor.fetchall()}
        expected = {"event_id", "case_id", "revision", "correlation_id",
                    "timestamp", "schema_version", "event_type", "payload",
                    "payload_digest"}
        self.assertEqual(columns, expected)

    def test_case_events_accepts_valid_insertion(self):
        self.conn.execute(
            "INSERT INTO case_events (event_id, case_id, revision, "
            "correlation_id, timestamp, schema_version, event_type, payload, payload_digest) "
            "VALUES ('ev1', 'c1', 1, 'corr', '2026-07-15T00:00:00Z', '1.0.0', "
            "'CaseCreated', '{}', 'sha256:digest')"
        )
        row = self.conn.execute("SELECT payload_digest FROM case_events WHERE event_id='ev1'").fetchone()
        self.assertEqual(row[0], "sha256:digest")

    def test_case_events_rejects_invalid_json_payload(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO case_events (event_id, case_id, revision, "
                "correlation_id, timestamp, schema_version, event_type, payload, payload_digest) "
                "VALUES ('ev1', 'c1', 1, 'corr', '2026-07-15T00:00:00Z', '1.0.0', "
                "'CaseCreated', 'not-json', 'sha256:digest')"
            )


class TestDelegationGrantsTable(unittest.TestCase):
    """Task 3: DelegationGrants — revoked enum CHECK."""

    def setUp(self):
        self.conn = _fresh_conn()
        self.conn.execute(
            "INSERT INTO cases (id, owner, jurisdiction, language, "
            "retention_state, state, created_at, updated_at) "
            "VALUES ('c1', 'user', 'IN-DL', 'en', 'standard_3yr', "
            "'Open', '2026-07-15', '2026-07-15')"
        )

    def tearDown(self):
        self.conn.close()

    def test_delegation_grants_rejects_bad_revoked_value(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO delegation_grants (grant_id, case_id, delegatee_id, "
                "delegated_by_owner, scope, granted_at, revoked) "
                "VALUES ('g1', 'c1', 'spouse', 'user', 'confirm_facts', "
                "'2026-07-15', 99)"
            )


class TestForeignKeyEnforcement(unittest.TestCase):
    """ON DELETE RESTRICT — SQL DELETE on cases is BLOCKED."""

    def setUp(self):
        self.conn = _fresh_conn()
        self.conn.execute(
            "INSERT INTO cases (id, owner, jurisdiction, language, "
            "retention_state, state, created_at, updated_at) "
            "VALUES ('c1', 'user', 'IN-DL', 'en', 'standard_3yr', "
            "'Open', '2026-07-15', '2026-07-15')"
        )

    def tearDown(self):
        self.conn.close()

    def test_fact_requires_valid_case(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO facts (id, case_id, value, sensitivity, provenance, "
                "status, confidence, created_at) "
                "VALUES ('f1', 'nonexistent', 'val', 'standard', '{}', "
                "'proposed', 0.9, '2026-07-15')"
            )

    def test_delete_case_blocked_by_fact(self):
        """ON DELETE RESTRICT: cannot DELETE case that has child facts."""
        self.conn.execute(
            "INSERT INTO facts (id, case_id, value, sensitivity, provenance, "
            "status, confidence, created_at) "
            "VALUES ('f1', 'c1', 'val', 'standard', '{}', "
            "'proposed', 0.9, '2026-07-15')"
        )
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("DELETE FROM cases WHERE id='c1'")

    def test_delete_case_blocked_by_audit_event(self):
        """ON DELETE RESTRICT: cannot DELETE case that has audit trail."""
        self.conn.execute(
            "INSERT INTO audit_events (id, case_id, action, actor, "
            "component_versions, policy_result, correlation_id, timestamp) "
            "VALUES ('a1', 'c1', 'create', 'user', '{}', 'ok', 'corr', '2026-07-15')"
        )
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("DELETE FROM cases WHERE id='c1'")

    def test_delete_case_blocked_unconditionally_by_trigger(self):
        """BEFORE DELETE trigger blocks deletion of any case, regardless of children."""
        with self.assertRaises((sqlite3.IntegrityError, sqlite3.OperationalError)) as ctx:
            self.conn.execute("DELETE FROM cases WHERE id='c1'")
        self.assertIn("Direct SQL deletion of cases is blocked", str(ctx.exception))

    def test_tombstone_path_allowed(self):
        """Setting is_deleted=1 is NOT blocked — this is the tombstone path."""
        self.conn.execute(
            "INSERT INTO facts (id, case_id, value, sensitivity, provenance, "
            "status, confidence, created_at) "
            "VALUES ('f1', 'c1', 'val', 'standard', '{}', "
            "'proposed', 0.9, '2026-07-15')"
        )
        self.conn.execute(
            "UPDATE cases SET is_deleted=1 WHERE id='c1'"
        )
        row = self.conn.execute(
            "SELECT is_deleted FROM cases WHERE id='c1'"
        ).fetchone()
        self.assertEqual(row[0], 1)
        # Child data still exists
        count = self.conn.execute(
            "SELECT COUNT(*) FROM facts WHERE case_id='c1'"
        ).fetchone()[0]
        self.assertEqual(count, 1)


class TestIndexes(unittest.TestCase):
    """Task 7: All common query patterns are indexed."""

    REQUIRED_INDEXES = {
        "idx_cases_owner",
        "idx_cases_state",
        "idx_facts_case",
        "idx_facts_status",
        "idx_fact_corrections_case",
        "idx_evidence_case",
        "idx_drafts_case",
        "idx_case_events_case",
        "idx_case_events_type",
        "idx_operations_case",
        "idx_audit_case",
        "idx_grants_delegatee",
        "idx_grants_case",
        "idx_legal_issues_case",
        "idx_applicable_laws_case",
        "idx_citations_case",
        "idx_strategies_case",
        "idx_strategy_citations_case",
        "idx_timeline_events_case",
        "idx_trust_reports_case",
        "idx_user_goals_case",
    }

    def setUp(self):
        self.conn = _fresh_conn()

    def tearDown(self):
        self.conn.close()

    def test_all_required_indexes_exist(self):
        indexes = {
            r[0] for r in
            self.conn.execute(
                "SELECT name FROM sqlite_master WHERE type='index'"
            ).fetchall()
        }
        # sqlite_autoindex_* indexes are created by PRIMARY KEY/FK declarations.
        # We only check named indexes.
        missing = self.REQUIRED_INDEXES - indexes
        self.assertSetEqual(missing, set(), f"Missing indexes: {missing}")


class TestStrategiesTable(unittest.TestCase):
    """Task 6: Strategies CHECK + JSON."""

    def setUp(self):
        self.conn = _fresh_conn()
        self.conn.execute(
            "INSERT INTO cases (id, owner, jurisdiction, language, "
            "retention_state, state, created_at, updated_at) "
            "VALUES ('c1', 'user', 'IN-DL', 'en', 'standard_3yr', "
            "'Open', '2026-07-15', '2026-07-15')"
        )

    def tearDown(self):
        self.conn.close()

    def test_strategies_rejects_invalid_action_risk(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO strategies (id, case_id, assumptions, dependencies, "
                "action_risk) "
                "VALUES ('s1', 'c1', '[]', '[]', 'invalid_risk')"
            )

    def test_strategies_accepts_all_valid_risk_levels(self):
        for risk in ['routine', 'sensitive', 'high', 'emergency']:
            with self.subTest(risk=risk):
                self.conn.execute(
                    "INSERT INTO strategies (id, case_id, assumptions, dependencies, "
                    "action_risk) "
                    "VALUES (?, 'c1', '[]', '[]', ?)",
                    (f"s-{risk}", risk)
                )

    def test_strategy_citations_enforces_foreign_keys(self):
        # Insert a valid strategy first
        self.conn.execute(
            "INSERT INTO strategies (id, case_id, assumptions, dependencies, action_risk) "
            "VALUES ('s1', 'c1', '[]', '[]', 'routine')"
        )
        
        # Insert a valid citation first
        self.conn.execute(
            "INSERT INTO citations (id, case_id, anchor_source_collection, anchor_version_id, anchor_section, verification_result) "
            "VALUES ('cit1', 'c1', 'IPC', '1860', 'Section 302', 'verified')"
        )

        # Valid insertion in strategy_citations
        self.conn.execute(
            "INSERT INTO strategy_citations (case_id, strategy_id, citation_id) "
            "VALUES ('c1', 's1', 'cit1')"
        )

        # Mismatched case_id or invalid strategy_id should fail due to foreign key
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO strategy_citations (case_id, strategy_id, citation_id) "
                "VALUES ('c1', 's_nonexistent', 'cit1')"
            )

        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO strategy_citations (case_id, strategy_id, citation_id) "
                "VALUES ('c1', 's1', 'cit_nonexistent')"
            )


class TestTimelineEventsTable(unittest.TestCase):
    """Task 6: TimelineEvents CHECK + JSON."""

    def setUp(self):
        self.conn = _fresh_conn()
        self.conn.execute(
            "INSERT INTO cases (id, owner, jurisdiction, language, "
            "retention_state, state, created_at, updated_at) "
            "VALUES ('c1', 'user', 'IN-DL', 'en', 'standard_3yr', "
            "'Open', '2026-07-15', '2026-07-15')"
        )

    def tearDown(self):
        self.conn.close()

    def test_timeline_events_rejects_invalid_date_certainty(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO timeline_events (id, case_id, source, date_certainty, "
                "timezone, event_date, computation_inputs) "
                "VALUES ('t1', 'c1', 'court', 'invalid_certainty', "
                "'Asia/Kolkata', '2026-07-15', '{}')"
            )


class TestTrustReportsTable(unittest.TestCase):
    """Task 6: TrustReports CHECK + JSON."""

    def setUp(self):
        self.conn = _fresh_conn()
        self.conn.execute(
            "INSERT INTO cases (id, owner, jurisdiction, language, "
            "retention_state, state, created_at, updated_at) "
            "VALUES ('c1', 'user', 'IN-DL', 'en', 'standard_3yr', "
            "'Open', '2026-07-15', '2026-07-15')"
        )

    def tearDown(self):
        self.conn.close()

    def test_trust_reports_rejects_invalid_risk(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO trust_reports (id, case_id, coverage, freshness, "
                "fact_completeness, privacy, risk, limitations) "
                "VALUES ('r1', 'c1', 'full', '2026-07-15', 'complete', 'private', "
                "'bad_risk', '[]')"
            )


class TestLegalIssuesTable(unittest.TestCase):
    """Task 5: LegalIssues CHECK."""

    def setUp(self):
        self.conn = _fresh_conn()
        self.conn.execute(
            "INSERT INTO cases (id, owner, jurisdiction, language, "
            "retention_state, state, created_at, updated_at) "
            "VALUES ('c1', 'user', 'IN-DL', 'en', 'standard_3yr', "
            "'Open', '2026-07-15', '2026-07-15')"
        )

    def tearDown(self):
        self.conn.close()

    def test_legal_issues_rejects_invalid_status(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO legal_issues (id, case_id, jurisdiction, timeframe, "
                "status, alternative_classifications) "
                "VALUES ('li1', 'c1', 'IN-DL', '2024-2026', 'bad_status', '[]')"
            )


class TestCitationsTable(unittest.TestCase):
    """Task 5: Citations CHECK."""

    def setUp(self):
        self.conn = _fresh_conn()
        self.conn.execute(
            "INSERT INTO cases (id, owner, jurisdiction, language, "
            "retention_state, state, created_at, updated_at) "
            "VALUES ('c1', 'user', 'IN-DL', 'en', 'standard_3yr', "
            "'Open', '2026-07-15', '2026-07-15')"
        )

    def tearDown(self):
        self.conn.close()

    def test_citations_rejects_invalid_verification_result(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO citations (id, case_id, anchor_source_collection, "
                "anchor_version_id, anchor_section, verification_result) "
                "VALUES ('ci1', 'c1', 'BNS', '2024', 's299', 'bad_result')"
            )


class TestUserGoalsTable(unittest.TestCase):
    """Milestone 1: User goals table tests."""

    def setUp(self):
        self.conn = _fresh_conn()
        self.conn.execute(
            "INSERT INTO cases (id, owner, jurisdiction, language, "
            "retention_state, state, created_at, updated_at) "
            "VALUES ('c1', 'user', 'IN-DL', 'en', 'standard_3yr', "
            "'Open', '2026-07-15', '2026-07-15')"
        )

    def tearDown(self):
        self.conn.close()

    def test_user_goals_table_has_all_columns(self):
        cursor = self.conn.execute("PRAGMA table_info(user_goals)")
        columns = {row[1] for row in cursor.fetchall()}
        expected = {"id", "case_id", "source_text", "language", "intent", "status"}
        self.assertEqual(columns, expected)

    def test_user_goals_rejects_invalid_status(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO user_goals (id, case_id, source_text, language, "
                "intent, status) "
                "VALUES ('g1', 'c1', 'help me', 'en', 'seek_bail', 'invalid_status')"
            )

    def test_user_goals_accepts_valid_statuses(self):
        for status in ['active', 'completed', 'cancelled']:
            with self.subTest(status=status):
                self.conn.execute(
                    "INSERT INTO user_goals (id, case_id, source_text, language, "
                    "intent, status) "
                    "VALUES (?, 'c1', 'help me', 'en', 'seek_bail', ?)",
                    (f"g-{status}", status)
                )

    def test_user_goals_requires_valid_case(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO user_goals (id, case_id, source_text, language, "
                "intent, status) "
                "VALUES ('g1', 'nonexistent', 'help me', 'en', 'seek_bail', 'active')"
            )


class TestOperationsTable(unittest.TestCase):
    """Verify operations columns, status validation, and case idempotency-key uniqueness per case."""

    def setUp(self):
        self.conn = _fresh_conn()
        self.conn.execute(
            "INSERT INTO cases (id, owner, jurisdiction, language, "
            "retention_state, state, created_at, updated_at) "
            "VALUES ('c1', 'user', 'IN-DL', 'en', 'standard_3yr', "
            "'Open', '2026-07-15', '2026-07-15')"
        )

    def tearDown(self):
        self.conn.close()

    def test_operations_table_has_all_columns(self):
        cursor = self.conn.execute("PRAGMA table_info(operations)")
        columns = {row[1] for row in cursor.fetchall()}
        expected = {"case_id", "idempotency_key", "command_type", "request_digest",
                    "status", "result_revision", "result_reference", "created_at", "updated_at"}
        self.assertEqual(columns, expected)

    def test_operations_status_validation(self):
        # Valid statuses
        for status in ['pending', 'completed', 'failed']:
            with self.subTest(status=status):
                self.conn.execute(
                    "INSERT INTO operations (case_id, idempotency_key, command_type, request_digest, "
                    "status, result_revision, result_reference, created_at, updated_at) "
                    "VALUES ('c1', ?, 'CreateCase', 'digest', ?, 1, 'ref', '2026-07-15', '2026-07-15')",
                    (f"key-{status}", status)
                )
        
        # Invalid status
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO operations (case_id, idempotency_key, command_type, request_digest, "
                "status, result_revision, result_reference, created_at, updated_at) "
                "VALUES ('c1', 'key-invalid', 'CreateCase', 'digest', 'invalid_status', 1, 'ref', '2026-07-15', '2026-07-15')"
            )

    def test_operations_idempotency_key_uniqueness_per_case(self):
        # Insert same idempotency key for the same case should fail
        self.conn.execute(
            "INSERT INTO operations (case_id, idempotency_key, command_type, request_digest, "
            "status, result_revision, result_reference, created_at, updated_at) "
            "VALUES ('c1', 'key1', 'CreateCase', 'digest', 'pending', 1, 'ref', '2026-07-15', '2026-07-15')"
        )
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO operations (case_id, idempotency_key, command_type, request_digest, "
                "status, result_revision, result_reference, created_at, updated_at) "
                "VALUES ('c1', 'key1', 'CreateCase2', 'digest2', 'completed', 2, 'ref2', '2026-07-15', '2026-07-15')"
            )

        # Insert same idempotency key for different cases should succeed (since key is (case_id, idempotency_key))
        self.conn.execute(
            "INSERT INTO cases (id, owner, jurisdiction, language, "
            "retention_state, state, created_at, updated_at) "
            "VALUES ('c2', 'user', 'IN-DL', 'en', 'standard_3yr', "
            "'Open', '2026-07-15', '2026-07-15')"
        )
        self.conn.execute(
            "INSERT INTO operations (case_id, idempotency_key, command_type, request_digest, "
            "status, result_revision, result_reference, created_at, updated_at) "
            "VALUES ('c2', 'key1', 'CreateCase', 'digest', 'pending', 1, 'ref', '2026-07-15', '2026-07-15')"
        )


class TestAppendOnlyTriggers(unittest.TestCase):
    """Verify that case_events and audit_events updates and deletes raise abort exceptions."""

    def setUp(self):
        self.conn = _fresh_conn()
        self.conn.execute(
            "INSERT INTO cases (id, owner, jurisdiction, language, "
            "retention_state, state, created_at, updated_at) "
            "VALUES ('c1', 'user', 'IN-DL', 'en', 'standard_3yr', "
            "'Open', '2026-07-15', '2026-07-15')"
        )
        # Populate one case event
        self.conn.execute(
            "INSERT INTO case_events (event_id, case_id, revision, "
            "correlation_id, timestamp, schema_version, event_type, payload, payload_digest) "
            "VALUES ('ev1', 'c1', 1, 'corr', '2026-07-15T00:00:00Z', '1.0.0', "
            "'CaseCreated', '{}', 'digest')"
        )
        # Populate one audit event
        self.conn.execute(
            "INSERT INTO audit_events (id, case_id, action, actor, "
            "component_versions, policy_result, correlation_id, timestamp) "
            "VALUES ('a1', 'c1', 'create', 'user', '{}', 'ok', 'corr', '2026-07-15')"
        )

    def tearDown(self):
        self.conn.close()

    def test_case_events_update_blocked(self):
        with self.assertRaises((sqlite3.IntegrityError, sqlite3.OperationalError)) as ctx:
            self.conn.execute("UPDATE case_events SET schema_version='2.0.0' WHERE event_id='ev1'")
        self.assertIn("Updates to case_events are not allowed", str(ctx.exception))

    def test_case_events_delete_blocked(self):
        with self.assertRaises((sqlite3.IntegrityError, sqlite3.OperationalError)) as ctx:
            self.conn.execute("DELETE FROM case_events WHERE event_id='ev1'")
        self.assertIn("Deletions from case_events are not allowed", str(ctx.exception))

    def test_audit_events_update_blocked(self):
        with self.assertRaises((sqlite3.IntegrityError, sqlite3.OperationalError)) as ctx:
            self.conn.execute("UPDATE audit_events SET actor='attacker' WHERE id='a1'")
        self.assertIn("Updates to audit_events are not allowed", str(ctx.exception))

    def test_audit_events_delete_blocked(self):
        with self.assertRaises((sqlite3.IntegrityError, sqlite3.OperationalError)) as ctx:
            self.conn.execute("DELETE FROM audit_events WHERE id='a1'")
        self.assertIn("Deletions from audit_events are not allowed", str(ctx.exception))


class TestSchemaMigrationsTable(unittest.TestCase):
    """Verify schema_migrations table columns and primary key."""

    def setUp(self):
        self.conn = _fresh_conn()

    def tearDown(self):
        self.conn.close()

    def test_schema_migrations_table_has_all_columns(self):
        cursor = self.conn.execute("PRAGMA table_info(schema_migrations)")
        columns = {row[1] for row in cursor.fetchall()}
        expected = {"version", "checksum", "applied_at"}
        self.assertEqual(columns, expected)

    def test_schema_migrations_version_is_primary_key(self):
        self.conn.execute(
            "INSERT INTO schema_migrations (version, checksum, applied_at) "
            "VALUES (1, 'hash1', '2026-07-15')"
        )
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO schema_migrations (version, checksum, applied_at) "
                "VALUES (1, 'hash2', '2026-07-15')"
            )


if __name__ == "__main__":
    unittest.main()
