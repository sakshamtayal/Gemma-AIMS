"""Empirical challenger verification tests for enums, triggers, and constraints."""

import sqlite3
import unittest
from packages.database import schema


def _fresh_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(schema.SCHEMA_SQL)
    return conn


class TestChallengerVerification(unittest.TestCase):

    def setUp(self):
        self.conn = _fresh_conn()
        # Create a base case for foreign key tests
        self.conn.execute(
            "INSERT INTO cases (id, owner, jurisdiction, language, retention_state, state, created_at, updated_at, is_deleted) "
            "VALUES ('c_test', 'owner_1', 'IN-DL', 'en', 'standard_3yr', 'Open', '2026-07-15T00:00:00Z', '2026-07-15T00:00:00Z', 0)"
        )

    def tearDown(self):
        self.conn.close()

    def test_cases_enum_constraints(self):
        # Invalid jurisdiction
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO cases (id, owner, jurisdiction, language, retention_state, state, created_at, updated_at) "
                "VALUES ('c_bad_jur', 'owner_1', 'IN-XX', 'en', 'standard_3yr', 'Open', '2026-07-15T00:00:00Z', '2026-07-15T00:00:00Z')"
            )

        # Invalid retention state
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO cases (id, owner, jurisdiction, language, retention_state, state, created_at, updated_at) "
                "VALUES ('c_bad_ret', 'owner_1', 'IN-DL', 'en', 'invalid_ret', 'Open', '2026-07-15T00:00:00Z', '2026-07-15T00:00:00Z')"
            )

        # Invalid case state
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO cases (id, owner, jurisdiction, language, retention_state, state, created_at, updated_at) "
                "VALUES ('c_bad_state', 'owner_1', 'IN-DL', 'en', 'standard_3yr', 'Pending', '2026-07-15T00:00:00Z', '2026-07-15T00:00:00Z')"
            )

        # Invalid is_deleted (must be 0 or 1)
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO cases (id, owner, jurisdiction, language, retention_state, state, created_at, updated_at, is_deleted) "
                "VALUES ('c_bad_del', 'owner_1', 'IN-DL', 'en', 'standard_3yr', 'Open', '2026-07-15T00:00:00Z', '2026-07-15T00:00:00Z', 2)"
            )

    def test_facts_constraints(self):
        # Invalid sensitivity
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO facts (id, case_id, value, sensitivity, provenance, status, confidence, created_at) "
                "VALUES ('f1', 'c_test', 'value', 'ultra-secret', '{}', 'proposed', 1.0, '2026-07-15T00:00:00Z')"
            )

        # Invalid status
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO facts (id, case_id, value, sensitivity, provenance, status, confidence, created_at) "
                "VALUES ('f2', 'c_test', 'value', 'standard', '{}', 'verified', 1.0, '2026-07-15T00:00:00Z')"
            )

        # Invalid confidence (over 1.0)
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO facts (id, case_id, value, sensitivity, provenance, status, confidence, created_at) "
                "VALUES ('f3', 'c_test', 'value', 'standard', '{}', 'proposed', 1.01, '2026-07-15T00:00:00Z')"
            )

        # Invalid confidence (under 0.0)
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO facts (id, case_id, value, sensitivity, provenance, status, confidence, created_at) "
                "VALUES ('f4', 'c_test', 'value', 'standard', '{}', 'proposed', -0.05, '2026-07-15T00:00:00Z')"
            )

        # Invalid JSON provenance
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO facts (id, case_id, value, sensitivity, provenance, status, confidence, created_at) "
                "VALUES ('f5', 'c_test', 'value', 'standard', 'not-valid-json', 'proposed', 0.5, '2026-07-15T00:00:00Z')"
            )

        # Valid JSON provenance but empty string
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO facts (id, case_id, value, sensitivity, provenance, status, confidence, created_at) "
                "VALUES ('f6', 'c_test', 'value', 'standard', '', 'proposed', 0.5, '2026-07-15T00:00:00Z')"
            )

    def test_fact_corrections_constraints(self):
        # Insert two base facts
        self.conn.execute(
            "INSERT INTO facts (id, case_id, value, sensitivity, provenance, status, confidence, created_at) "
            "VALUES ('f1', 'c_test', 'value1', 'standard', '{}', 'proposed', 1.0, '2026-07-15T00:00:00Z')"
        )
        self.conn.execute(
            "INSERT INTO facts (id, case_id, value, sensitivity, provenance, status, confidence, created_at) "
            "VALUES ('f2', 'c_test', 'value2', 'standard', '{}', 'proposed', 1.0, '2026-07-15T00:00:00Z')"
        )

        # Self-correction check (fact_id != corrected_fact_id)
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO fact_corrections (case_id, fact_id, corrected_fact_id, created_at) "
                "VALUES ('c_test', 'f1', 'f1', '2026-07-15T00:00:00Z')"
            )

        # Valid correction should succeed
        self.conn.execute(
            "INSERT INTO fact_corrections (case_id, fact_id, corrected_fact_id, created_at) "
            "VALUES ('c_test', 'f2', 'f1', '2026-07-15T00:00:00Z')"
        )

        # Duplicate correction successor check (f2 already has successor f1)
        self.conn.execute(
            "INSERT INTO facts (id, case_id, value, sensitivity, provenance, status, confidence, created_at) "
            "VALUES ('f3', 'c_test', 'value3', 'standard', '{}', 'proposed', 1.0, '2026-07-15T00:00:00Z')"
        )
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO fact_corrections (case_id, fact_id, corrected_fact_id, created_at) "
                "VALUES ('c_test', 'f2', 'f3', '2026-07-15T00:00:00Z')"
            )

        # A successor Fact is created by exactly one correction command and
        # cannot be reused to replace a different source Fact.
        self.conn.execute(
            "INSERT INTO facts (id, case_id, value, sensitivity, provenance, status, confidence, created_at) "
            "VALUES ('f4', 'c_test', 'value4', 'standard', '{}', 'proposed', 1.0, '2026-07-15T00:00:00Z')"
        )
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO fact_corrections (case_id, fact_id, corrected_fact_id, created_at) "
                "VALUES ('c_test', 'f4', 'f1', '2026-07-15T00:00:00Z')"
            )

    def test_evidence_constraints(self):
        # Invalid access_scope
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO evidence (id, case_id, integrity_hash, origin, access_scope, parser_state, created_at) "
                "VALUES ('e1', 'c_test', 'hash1', 'origin1', 'invalid_scope', 'pending', '2026-07-15T00:00:00Z')"
            )

        # Invalid parser_state
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO evidence (id, case_id, integrity_hash, origin, access_scope, parser_state, created_at) "
                "VALUES ('e2', 'c_test', 'hash1', 'origin1', 'case_private', 'invalid_state', '2026-07-15T00:00:00Z')"
            )

    def test_drafts_constraints(self):
        # Invalid verification_state
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO drafts (id, case_id, template_version, verification_state, approval_state, fact_bindings, placeholders, created_at) "
                "VALUES ('d1', 'c_test', 'v1.0', 'invalid_state', 'draft', '{}', '[]', '2026-07-15T00:00:00Z')"
            )

        # Invalid approval_state
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO drafts (id, case_id, template_version, verification_state, approval_state, fact_bindings, placeholders, created_at) "
                "VALUES ('d2', 'c_test', 'v1.0', 'pending', 'invalid_state', '{}', '[]', '2026-07-15T00:00:00Z')"
            )

        # Invalid JSON fact_bindings
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO drafts (id, case_id, template_version, verification_state, approval_state, fact_bindings, placeholders, created_at) "
                "VALUES ('d3', 'c_test', 'v1.0', 'pending', 'draft', '{invalid}', '[]', '2026-07-15T00:00:00Z')"
            )

        # Invalid JSON placeholders
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO drafts (id, case_id, template_version, verification_state, approval_state, fact_bindings, placeholders, created_at) "
                "VALUES ('d4', 'c_test', 'v1.0', 'pending', 'draft', '{}', '[invalid]', '2026-07-15T00:00:00Z')"
            )

    def test_delegation_grants_constraints(self):
        # Invalid revoked value (must be 0 or 1)
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO delegation_grants (grant_id, case_id, delegatee_id, delegated_by_owner, scope, granted_at, revoked) "
                "VALUES ('g1', 'c_test', 'delegatee', 'owner_1', 'all', '2026-07-15T00:00:00Z', 3)"
            )

    def test_case_events_constraints(self):
        # Invalid JSON payload
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO case_events (event_id, case_id, revision, correlation_id, timestamp, schema_version, event_type, payload, payload_digest) "
                "VALUES ('ev1', 'c_test', 1, 'corr1', '2026-07-15T00:00:00Z', '1.0.0', 'type1', 'invalid_json', 'digest1')"
            )

    def test_audit_events_constraints(self):
        # Invalid JSON component_versions
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO audit_events (id, case_id, action, actor, component_versions, policy_result, correlation_id, timestamp) "
                "VALUES ('a1', 'c_test', 'action1', 'actor1', 'invalid_json', 'ok', 'corr1', '2026-07-15T00:00:00Z')"
            )

    def test_legal_issues_constraints(self):
        # Invalid jurisdiction
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO legal_issues (id, case_id, jurisdiction, timeframe, status, alternative_classifications) "
                "VALUES ('li1', 'c_test', 'IN-XX', '2026', 'candidate', '[]')"
            )

        # Invalid status
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO legal_issues (id, case_id, jurisdiction, timeframe, status, alternative_classifications) "
                "VALUES ('li2', 'c_test', 'IN-DL', '2026', 'invalid_status', '[]')"
            )

        # Invalid JSON alternative_classifications
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO legal_issues (id, case_id, jurisdiction, timeframe, status, alternative_classifications) "
                "VALUES ('li3', 'c_test', 'IN-DL', '2026', 'candidate', 'invalid_json')"
            )

    def test_citations_constraints(self):
        # Insert a valid legal issue first for FK constraint
        self.conn.execute(
            "INSERT INTO legal_issues (id, case_id, jurisdiction, timeframe, status, alternative_classifications) "
            "VALUES ('li_test', 'c_test', 'IN-DL', '2026', 'candidate', '[]')"
        )
        # Insert a valid applicable law first for FK constraint
        self.conn.execute(
            "INSERT INTO applicable_laws (id, case_id, legal_issue_id, authority_version, effective_period_start, applicability_rationale) "
            "VALUES ('al_test', 'c_test', 'li_test', 'v1', '2026', 'rationale')"
        )

        # Invalid verification_result
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO citations (id, case_id, applicable_law_id, anchor_source_collection, anchor_version_id, anchor_section, verification_result) "
                "VALUES ('cit1', 'c_test', 'al_test', 'coll1', 'v1', 'sec1', 'invalid_result')"
            )

    def test_strategies_constraints(self):
        # Invalid action_risk
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO strategies (id, case_id, assumptions, dependencies, action_risk) "
                "VALUES ('s1', 'c_test', '[]', '[]', 'invalid_risk')"
            )

        # Invalid JSON assumptions
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO strategies (id, case_id, assumptions, dependencies, action_risk) "
                "VALUES ('s2', 'c_test', 'invalid_json', '[]', 'routine')"
            )

        # Invalid JSON dependencies
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO strategies (id, case_id, assumptions, dependencies, action_risk) "
                "VALUES ('s3', 'c_test', '[]', 'invalid_json', 'routine')"
            )

    def test_timeline_events_constraints(self):
        # Invalid date_certainty
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO timeline_events (id, case_id, source, date_certainty, timezone, event_date, computation_inputs) "
                "VALUES ('t1', 'c_test', 'src1', 'invalid_certainty', 'UTC', '2026-07-15T00:00:00Z', '{}')"
            )

        # Invalid JSON computation_inputs
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO timeline_events (id, case_id, source, date_certainty, timezone, event_date, computation_inputs) "
                "VALUES ('t2', 'c_test', 'src1', 'certain', 'UTC', '2026-07-15T00:00:00Z', 'invalid_json')"
            )

    def test_trust_reports_constraints(self):
        # Invalid risk
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO trust_reports (id, case_id, coverage, freshness, fact_completeness, privacy, risk, limitations) "
                "VALUES ('tr1', 'c_test', 'cov1', 'fresh1', 'comp1', 'priv1', 'invalid_risk', '[]')"
            )

        # Invalid JSON limitations
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO trust_reports (id, case_id, coverage, freshness, fact_completeness, privacy, risk, limitations) "
                "VALUES ('tr2', 'c_test', 'cov1', 'fresh1', 'comp1', 'priv1', 'routine', 'invalid_json')"
            )

    def test_user_goals_constraints(self):
        # Invalid status
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO user_goals (id, case_id, source_text, language, intent, status) "
                "VALUES ('ug1', 'c_test', 'text1', 'en', 'intent1', 'invalid_status')"
            )

    def test_operations_constraints(self):
        # Invalid status
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO operations (case_id, idempotency_key, command_type, request_digest, status, created_at, updated_at) "
                "VALUES ('c_test', 'key1', 'cmd1', 'digest1', 'invalid_status', '2026-07-15T00:00:00Z', '2026-07-15T00:00:00Z')"
            )

        # Unique constraint on (case_id, idempotency_key)
        self.conn.execute(
            "INSERT INTO operations (case_id, idempotency_key, command_type, request_digest, status, created_at, updated_at) "
            "VALUES ('c_test', 'key1', 'cmd1', 'digest1', 'pending', '2026-07-15T00:00:00Z', '2026-07-15T00:00:00Z')"
        )
        # Re-inserting the same key on the same case should fail
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO operations (case_id, idempotency_key, command_type, request_digest, status, created_at, updated_at) "
                "VALUES ('c_test', 'key1', 'cmd2', 'digest2', 'completed', '2026-07-15T00:00:00Z', '2026-07-15T00:00:00Z')"
            )

        # Same key on a different case should succeed
        self.conn.execute(
            "INSERT INTO cases (id, owner, jurisdiction, language, retention_state, state, created_at, updated_at) "
            "VALUES ('c_other', 'owner_1', 'IN-DL', 'en', 'standard_3yr', 'Open', '2026-07-15T00:00:00Z', '2026-07-15T00:00:00Z')"
        )
        self.conn.execute(
            "INSERT INTO operations (case_id, idempotency_key, command_type, request_digest, status, created_at, updated_at) "
            "VALUES ('c_other', 'key1', 'cmd1', 'digest1', 'pending', '2026-07-15T00:00:00Z', '2026-07-15T00:00:00Z')"
        )

    def test_triggers_block_deletes_and_updates(self):
        # 1. Block delete on cases
        with self.assertRaises((sqlite3.IntegrityError, sqlite3.OperationalError)) as ctx:
            self.conn.execute("DELETE FROM cases WHERE id = 'c_test'")
        self.assertIn("Direct SQL deletion of cases is blocked. Use soft delete (is_deleted=1) instead.", str(ctx.exception))

        # Insert events for testing
        self.conn.execute(
            "INSERT INTO case_events (event_id, case_id, revision, correlation_id, timestamp, schema_version, event_type, payload, payload_digest) "
            "VALUES ('ev_test', 'c_test', 1, 'corr1', '2026-07-15T00:00:00Z', '1.0.0', 'type1', '{}', 'digest1')"
        )
        self.conn.execute(
            "INSERT INTO audit_events (id, case_id, action, actor, component_versions, policy_result, correlation_id, timestamp) "
            "VALUES ('a_test', 'c_test', 'action1', 'actor1', '{}', 'ok', 'corr1', '2026-07-15T00:00:00Z')"
        )

        # 2. Block update on case_events
        with self.assertRaises((sqlite3.IntegrityError, sqlite3.OperationalError)) as ctx:
            self.conn.execute("UPDATE case_events SET event_type = 'changed' WHERE event_id = 'ev_test'")
        self.assertIn("Updates to case_events are not allowed (append-only).", str(ctx.exception))

        # 3. Block delete on case_events
        with self.assertRaises((sqlite3.IntegrityError, sqlite3.OperationalError)) as ctx:
            self.conn.execute("DELETE FROM case_events WHERE event_id = 'ev_test'")
        self.assertIn("Deletions from case_events are not allowed (append-only).", str(ctx.exception))

        # 4. Block update on audit_events
        with self.assertRaises((sqlite3.IntegrityError, sqlite3.OperationalError)) as ctx:
            self.conn.execute("UPDATE audit_events SET action = 'changed' WHERE id = 'a_test'")
        self.assertIn("Updates to audit_events are not allowed (append-only).", str(ctx.exception))

        # 5. Block delete on audit_events
        with self.assertRaises((sqlite3.IntegrityError, sqlite3.OperationalError)) as ctx:
            self.conn.execute("DELETE FROM audit_events WHERE id = 'a_test'")
        self.assertIn("Deletions from audit_events are not allowed (append-only).", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
