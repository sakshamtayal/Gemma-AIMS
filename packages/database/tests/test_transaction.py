"""Tests for the UnitOfWork transaction manager.

Verifies:
  - Auto-commit on clean exit, auto-rollback on exception
  - Explicit .commit() / .rollback() inside the block
  - Nested / re-entrant UnitOfWork on same connection raises TransactionError
  - A completed UnitOfWork cannot be reused
  - sqlite3 operational errors during commit become TransactionError
  - Operations outside UnitOfWork blocks are not tracked
  - Lifecycle transitions: NEW → ACTIVE → COMMITTED | ROLLED_BACK
"""

import sqlite3
import unittest
from packages.database import UnitOfWork, TransactionState, TransactionError
from packages.database.migrations import migrate
from packages.database.schema import SCHEMA_SQL


def _fresh_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA foreign_keys = ON")
    migrate(conn)
    return conn


class TestTransactionCommitsCleanInsert(unittest.TestCase):
    def setUp(self):
        self.conn = _fresh_conn()

    def tearDown(self):
        self.conn.close()

    def test_transaction_commits_clean_insert(self):
        with UnitOfWork(self.conn) as uow:
            uow.conn.execute(
                "INSERT INTO cases (id, owner, jurisdiction, language, "
                "retention_state, state, created_at, updated_at) "
                "VALUES ('c1', 'user', 'IN-DL', 'en', 'standard_3yr', "
                "'Open', '2026-07-15', '2026-07-15')"
            )
        # After clean exit, row is committed and queryable
        row = self.conn.execute("SELECT id FROM cases WHERE id='c1'").fetchone()
        self.assertIsNotNone(row)
        self.assertEqual(row[0], "c1")


class TestTransactionRollsBackOnException(unittest.TestCase):
    def setUp(self):
        self.conn = _fresh_conn()

    def tearDown(self):
        self.conn.close()

    def test_transaction_rolls_back_on_any_exception(self):
        with self.assertRaises(ValueError):
            with UnitOfWork(self.conn) as uow:
                uow.conn.execute(
                    "INSERT INTO cases (id, owner, jurisdiction, language, "
                    "retention_state, state, created_at, updated_at) "
                    "VALUES ('c1', 'user', 'IN-DL', 'en', 'standard_3yr', "
                    "'Open', '2026-07-15', '2026-07-15')"
                )
                raise ValueError("simulated domain error")
        # Row must NOT exist — rollback occurred
        row = self.conn.execute("SELECT id FROM cases WHERE id='c1'").fetchone()
        self.assertIsNone(row)


class TestExplicitCommitInsideBlock(unittest.TestCase):
    def setUp(self):
        self.conn = _fresh_conn()

    def tearDown(self):
        self.conn.close()

    def test_explicit_commit_inside_block(self):
        uow = UnitOfWork(self.conn)
        with uow:
            uow.conn.execute(
                "INSERT INTO cases (id, owner, jurisdiction, language, "
                "retention_state, state, created_at, updated_at) "
                "VALUES ('c1', 'user', 'IN-DL', 'en', 'standard_3yr', "
                "'Open', '2026-07-15', '2026-07-15')"
            )
            uow.commit()
            # After explicit commit, changes are visible
            row = self.conn.execute("SELECT id FROM cases WHERE id='c1'").fetchone()
            self.assertIsNotNone(row)
            self.assertEqual(uow.state, TransactionState.COMMITTED)
        # Exit is a no-op because state is already COMMITTED
        self.assertEqual(uow.state, TransactionState.COMMITTED)

    def test_terminal_uow_does_not_expose_connection_for_new_writes(self):
        uow = UnitOfWork(self.conn)
        with uow:
            uow.conn.execute(
                "INSERT INTO cases (id, owner, jurisdiction, language, "
                "retention_state, state, created_at, updated_at) "
                "VALUES ('c1', 'user', 'IN-DL', 'en', 'standard_3yr', "
                "'Open', '2026-07-15', '2026-07-15')"
            )
            uow.commit()
            with self.assertRaises(TransactionError):
                uow.conn.execute("SELECT 1")
        self.assertFalse(self.conn.in_transaction)


class TestExplicitRollbackInsideBlock(unittest.TestCase):
    def setUp(self):
        self.conn = _fresh_conn()

    def tearDown(self):
        self.conn.close()

    def test_explicit_rollback_allows_safe_aborts(self):
        uow = UnitOfWork(self.conn)
        with uow:
            uow.conn.execute(
                "INSERT INTO cases (id, owner, jurisdiction, language, "
                "retention_state, state, created_at, updated_at) "
                "VALUES ('c1', 'user', 'IN-DL', 'en', 'standard_3yr', "
                "'Open', '2026-07-15', '2026-07-15')"
            )
            uow.rollback()
            self.assertEqual(uow.state, TransactionState.ROLLED_BACK)
        # Row must NOT exist
        row = self.conn.execute("SELECT id FROM cases WHERE id='c1'").fetchone()
        self.assertIsNone(row)


class TestNestedTransactionRaisesError(unittest.TestCase):
    def setUp(self):
        self.conn = _fresh_conn()

    def tearDown(self):
        self.conn.close()

    def test_nested_transaction_attempt_raises_transaction_error(self):
        with UnitOfWork(self.conn) as parent:
            with self.assertRaises(TransactionError):
                with UnitOfWork(self.conn):
                    pass  # should never get here

    def test_reentrant_same_uow_raises_transaction_error(self):
        uow = UnitOfWork(self.conn)
        with uow:
            with self.assertRaises(TransactionError):
                uow.__enter__()  # explicit re-entrancy attempt


class TestExternalTransactionBoundary(unittest.TestCase):
    def setUp(self):
        self.conn = _fresh_conn()

    def tearDown(self):
        self.conn.close()

    def test_unit_of_work_rejects_a_preexisting_external_transaction(self):
        # sqlite3 DML starts an implicit transaction under its default mode.
        self.conn.execute(
            "INSERT INTO cases (id, owner, jurisdiction, language, "
            "retention_state, state, created_at, updated_at) "
            "VALUES ('outside', 'user', 'IN-DL', 'en', 'standard_3yr', "
            "'Open', '2026-07-15', '2026-07-15')"
        )
        self.assertTrue(self.conn.in_transaction)
        with self.assertRaises(TransactionError):
            with UnitOfWork(self.conn):
                pass
        self.conn.rollback()


class TestSqlite3ExceptionTranslation(unittest.TestCase):
    def setUp(self):
        self.conn = _fresh_conn()

    def tearDown(self):
        self.conn.close()

    def test_sqlite3_exception_translation(self):
        """A sqlite3.OperationalError inside the block should propagate."""
        # We cause a real sqlite error by inserting a duplicate primary key.
        # First insert succeeds, second violates PK constraint.
        with UnitOfWork(self.conn) as uow:
            uow.conn.execute(
                "INSERT INTO cases (id, owner, jurisdiction, language, "
                "retention_state, state, created_at, updated_at) "
                "VALUES ('c1', 'user', 'IN-DL', 'en', 'standard_3yr', "
                "'Open', '2026-07-15', '2026-07-15')"
            )
        # Now insert again in a new transaction — duplicate PK
        with self.assertRaises(sqlite3.IntegrityError):
            with UnitOfWork(self.conn) as uow:
                uow.conn.execute(
                    "INSERT INTO cases (id, owner, jurisdiction, language, "
                    "retention_state, state, created_at, updated_at) "
                    "VALUES ('c1', 'user', 'IN-DL', 'en', 'standard_3yr', "
                    "'Open', '2026-07-15', '2026-07-15')"
                )
        # The IntegrityError was raised, transaction rolled back automatically.

    def test_commit_failure_raises_transaction_error(self):
        """If COMMIT itself fails, we should raise TransactionError.

        We trigger a real commit failure by closing the connection inside
        the block (after writes) and then letting __exit__ attempt commit.
        A closed connection raises sqlite3.ProgrammingError on commit.
        """
        uow = UnitOfWork(self.conn)
        with self.assertRaises(TransactionError):
            with uow:
                uow.conn.execute(
                    "INSERT INTO cases (id, owner, jurisdiction, language, "
                    "retention_state, state, created_at, updated_at) "
                    "VALUES ('c1', 'user', 'IN-DL', 'en', 'standard_3yr', "
                    "'Open', '2026-07-15', '2026-07-15')"
                )
                # Force commit to fail by closing the underlying connection
                self.conn.close()
        # State should be ROLLED_BACK after commit failure
        self.assertEqual(uow.state, TransactionState.ROLLED_BACK)


class TestLifecycleStates(unittest.TestCase):
    def setUp(self):
        self.conn = _fresh_conn()

    def tearDown(self):
        self.conn.close()

    def test_lifecycle_new_to_committed(self):
        uow = UnitOfWork(self.conn)
        self.assertEqual(uow.state, TransactionState.NEW)
        with uow:
            self.assertEqual(uow.state, TransactionState.ACTIVE)
        self.assertEqual(uow.state, TransactionState.COMMITTED)

    def test_lifecycle_new_to_rolled_back(self):
        uow = UnitOfWork(self.conn)
        self.assertEqual(uow.state, TransactionState.NEW)
        with self.assertRaises(ValueError):
            with uow:
                self.assertEqual(uow.state, TransactionState.ACTIVE)
                raise ValueError("abort")
        self.assertEqual(uow.state, TransactionState.ROLLED_BACK)


class TestNoReuseAfterCompletion(unittest.TestCase):
    def setUp(self):
        self.conn = _fresh_conn()

    def tearDown(self):
        self.conn.close()

    def test_cannot_reuse_committed_uow(self):
        uow = UnitOfWork(self.conn)
        with uow:
            pass  # commits
        with self.assertRaises(TransactionError):
            with uow:
                pass

    def test_cannot_reuse_rolled_back_uow(self):
        uow = UnitOfWork(self.conn)
        with self.assertRaises(ValueError):
            with uow:
                raise ValueError("abort")
        with self.assertRaises(TransactionError):
            with uow:
                pass

    def test_commit_on_inactive_raises(self):
        uow = UnitOfWork(self.conn)
        with self.assertRaises(TransactionError):
            uow.commit()

    def test_rollback_on_inactive_raises(self):
        uow = UnitOfWork(self.conn)
        with self.assertRaises(TransactionError):
            uow.rollback()


class TestInvalidConnectionType(unittest.TestCase):
    def test_non_sqlite_connection_rejected(self):
        with self.assertRaises(TransactionError):
            UnitOfWork("not a connection")  # type: ignore


if __name__ == "__main__":
    unittest.main()
