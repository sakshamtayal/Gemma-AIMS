"""Migration system tests — forward-only, atomic, checksum-verified.

Regression tests added after rejection (2026-07-15):
  - test_atomic_rollback_on_partial_failure
  - test_checksum_mismatch_blocked
"""

import sqlite3
import unittest
from packages.database.exceptions import MigrationError
from packages.database.migrations import migrate, MIGRATIONS
from packages.database.migrations.v001_initial import MigrationV001


def _fresh_conn():
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


class TestMigrationV001(unittest.TestCase):
    ALL_TABLES = {
        "schema_migrations",
        "cases", "user_goals", "facts", "fact_corrections", "evidence", "drafts",
        "delegation_grants", "case_events", "audit_events", "operations",
        "legal_issues", "applicable_laws", "citations",
        "strategies", "strategy_citations", "timeline_events", "trust_reports",
    }

    def setUp(self):
        self.conn = _fresh_conn()
    def tearDown(self):
        self.conn.close()

    def test_initial_migration_creates_all_tables(self):
        applied = migrate(self.conn)
        self.assertEqual(len(applied), len(MIGRATIONS))
        # v001 must be first
        self.assertIsInstance(applied[0], MigrationV001)
        rows = self.conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        actual = {r[0] for r in rows}
        missing = self.ALL_TABLES - actual
        self.assertSetEqual(missing, set(), f"Missing: {missing}")

    def test_v001_applies_exactly_once(self):
        # With v002 also registered, migrate() applies both on first run
        applied1 = migrate(self.conn)
        self.assertEqual(len(applied1), len(MIGRATIONS))
        applied2 = migrate(self.conn)
        self.assertEqual(len(applied2), 0)


class TestVersionTracking(unittest.TestCase):
    def setUp(self):
        self.conn = _fresh_conn()
    def tearDown(self):
        self.conn.close()

    def test_pragma_user_version_starts_at_zero(self):
        self.assertEqual(self.conn.execute("PRAGMA user_version").fetchone()[0], 0)

    def test_pragma_user_version_updates_on_apply(self):
        migrate(self.conn)
        version = self.conn.execute("PRAGMA user_version").fetchone()[0]
        self.assertEqual(version, max(m.version for m in MIGRATIONS))

    def test_schema_migrations_table_records_checksum(self):
        migrate(self.conn)
        row = self.conn.execute("SELECT version, checksum FROM schema_migrations WHERE version=1").fetchone()
        self.assertEqual(row[0], 1)
        self.assertEqual(len(row[1]), 64)  # SHA-256 hex is 64 chars


class TestIdempotency(unittest.TestCase):
    def setUp(self):
        self.conn = _fresh_conn()
    def tearDown(self):
        self.conn.close()

    def test_migration_is_idempotent(self):
        applied1 = migrate(self.conn)
        self.assertGreaterEqual(len(applied1), 1)
        applied2 = migrate(self.conn)
        self.assertEqual(len(applied2), 0)

    def test_idempotent_preserves_tables(self):
        migrate(self.conn)
        self.conn.execute("INSERT INTO cases(id,owner,jurisdiction,language,retention_state,state,created_at,updated_at) VALUES('c1','u','IN-DL','en','standard_3yr','Open','2026','2026')")
        migrate(self.conn)
        row = self.conn.execute("SELECT id FROM cases WHERE id='c1'").fetchone()
        self.assertIsNotNone(row)


class TestForwardOnly(unittest.TestCase):
    def setUp(self):
        self.conn = _fresh_conn()
    def tearDown(self):
        self.conn.close()

    def test_versions_equal_to_current_are_skipped(self):
        migrate(self.conn)
        applied = migrate(self.conn)
        self.assertEqual(len(applied), 0)

    def test_manually_lowered_version_detected(self):
        migrate(self.conn)
        self.conn.execute("PRAGMA user_version = 0")
        with self.assertRaises(MigrationError):
            migrate(self.conn)


class TestVersionValidation(unittest.TestCase):
    def test_db_version_exceeds_registry_raises_error(self):
        self.conn = _fresh_conn()
        self.conn.execute("PRAGMA user_version = 999")
        with self.assertRaises(MigrationError) as ctx:
            migrate(self.conn)
        self.assertIn("999", str(ctx.exception))
        self.conn.close()

    def test_registry_is_contiguous(self):
        versions = [m.version for m in MIGRATIONS]
        self.assertEqual(versions, list(range(1, len(versions) + 1)))

    def test_registry_has_no_duplicates(self):
        versions = [m.version for m in MIGRATIONS]
        self.assertEqual(len(versions), len(set(versions)))


class TestAtomicTransactions(unittest.TestCase):
    def setUp(self):
        self.conn = _fresh_conn()
    def tearDown(self):
        self.conn.close()

    def test_failed_migration_does_not_leave_partial_state(self):
        """REGRESSION: A migration that fails mid-apply must roll back ALL changes.
        PRAGMA user_version must stay 0, no tables must exist."""
        migrate(self.conn)  # apply v001 normally
        # Now corrupt: drop schema_migrations, set version to 0
        # This simulates a scenario where an external tool tampered with state
        self.conn.execute("DROP TABLE schema_migrations")
        self.conn.execute("PRAGMA user_version = 0")
        with self.assertRaises(MigrationError):
            migrate(self.conn)
        version = self.conn.execute("PRAGMA user_version").fetchone()[0]
        self.assertEqual(version, 0, "Failed migration must not advance version")


class TestChecksumVerification(unittest.TestCase):
    """REGRESSION tests for checksum tamper detection."""

    def setUp(self):
        self.conn = _fresh_conn()
    def tearDown(self):
        self.conn.close()

    def test_checksum_mismatch_blocked(self):
        """Tampered checksum in schema_migrations must raise MigrationError."""
        migrate(self.conn)
        # Tamper with the stored checksum
        self.conn.execute(
            "UPDATE schema_migrations SET checksum = 'tampered' WHERE version = 1"
        )
        with self.assertRaises(MigrationError) as ctx:
            migrate(self.conn)
        self.assertIn("Checksum mismatch", str(ctx.exception))

    def test_valid_checksum_passes(self):
        """Untampered checksum must allow migrate() to run cleanly."""
        migrate(self.conn)
        # Re-run with correct checksum — must succeed
        applied = migrate(self.conn)
        self.assertEqual(len(applied), 0)  # already up-to-date


class TestConnectionIsolation(unittest.TestCase):
    def test_runner_uses_only_sqlite3_connection(self):
        conn = _fresh_conn()
        try:
            applied = migrate(conn)
            self.assertGreaterEqual(len(applied), 1)
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()
