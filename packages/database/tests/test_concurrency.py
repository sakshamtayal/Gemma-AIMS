"""Optimistic concurrency tests — SQL-level compare-and-swap.

Tests verify:
  - the internal CAS primitive succeeds when revision matches
  - the internal CAS primitive raises RevisionConflictError when revision mismatches
  - Sequential bumps work correctly
  - Concurrency inside a UnitOfWork transaction
  - the internal existence helper detects existing and non-existing cases
"""

import os
import sqlite3
import tempfile
import threading
import unittest
from packages.database.schema import SCHEMA_SQL
from packages.database.transaction import UnitOfWork, TransactionState
from packages.database.concurrency import _bump_case_revision, _verify_case_exists
from packages.domain.exceptions import RevisionConflictError


def _fresh_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA_SQL)
    conn.commit()  # ensure no residual transaction from executescript
    return conn


def _insert_case(conn: sqlite3.Connection, case_id: str = "c1") -> None:
    conn.execute(
        "INSERT INTO cases (id, owner, jurisdiction, language, "
        "retention_state, state, revision, created_at, updated_at) "
        "VALUES (?, 'u', 'IN-DL', 'en', 'standard_3yr', 'Open', "
        "1, datetime('now'), datetime('now'))",
        (case_id,),
    )
    conn.commit()  # ensure INSERT is flushed so BEGIN IMMEDIATE can start clean


class TestBumpCaseRevision(unittest.TestCase):

    def setUp(self):
        self.conn = _fresh_conn()

    def tearDown(self):
        self.conn.close()

    def test_successful_bump_returns_new_revision(self):
        _insert_case(self.conn)
        new_rev = _bump_case_revision(self.conn, "c1", expected_revision=1)
        self.assertEqual(new_rev, 2)

    def test_revision_mismatch_raises_revision_conflict_error(self):
        _insert_case(self.conn)
        # Current revision is 1, but we pass expected_revision=2
        with self.assertRaises(RevisionConflictError) as ctx:
            _bump_case_revision(self.conn, "c1", expected_revision=2)
        self.assertIn("c1", str(ctx.exception))
        self.assertIn("2", str(ctx.exception))

    def test_wrong_case_id_raises_revision_conflict_error(self):
        _insert_case(self.conn, "real-case")
        with self.assertRaises(RevisionConflictError):
            _bump_case_revision(self.conn, "ghost", expected_revision=1)

    def test_sequential_bumps_increment_correctly(self):
        _insert_case(self.conn)
        for exp in [1, 2, 3, 4, 5]:
            new_rev = _bump_case_revision(self.conn, "c1", expected_revision=exp)
            self.assertEqual(new_rev, exp + 1)

    def test_bump_after_stale_read_fails(self):
        """Simulate: thread A reads revision=1, thread B bumps to 2.
        Thread A tries to bump with expected_revision=1 → conflict."""
        _insert_case(self.conn)
        # Thread B bumps first
        _bump_case_revision(self.conn, "c1", expected_revision=1)
        # Thread A's stale read tries to bump
        with self.assertRaises(RevisionConflictError):
            _bump_case_revision(self.conn, "c1", expected_revision=1)

    def test_tombstoned_case_cannot_be_bumped(self):
        _insert_case(self.conn)
        self.conn.execute("UPDATE cases SET is_deleted=1 WHERE id='c1'")
        with self.assertRaises(RevisionConflictError):
            _bump_case_revision(self.conn, "c1", expected_revision=1)


class TestBumpInsideUnitOfWork(unittest.TestCase):

    def setUp(self):
        self.conn = _fresh_conn()

    def tearDown(self):
        self.conn.close()

    def test_bump_inside_uow_commits(self):
        _insert_case(self.conn)
        with UnitOfWork(self.conn) as uow:
            self.assertTrue(uow.is_active)
            new_rev = _bump_case_revision(uow.conn, "c1", expected_revision=1)
            self.assertEqual(new_rev, 2)
        self.assertEqual(uow.state, TransactionState.COMMITTED)
        # Verify the bump persisted
        rev = self.conn.execute(
            "SELECT revision FROM cases WHERE id='c1'"
        ).fetchone()[0]
        self.assertEqual(rev, 2)

    def test_bump_inside_uow_rolls_back(self):
        _insert_case(self.conn)
        with self.assertRaises(RuntimeError):
            with UnitOfWork(self.conn) as uow:
                _bump_case_revision(uow.conn, "c1", expected_revision=1)
                raise RuntimeError("boom")
        self.assertEqual(uow.state, TransactionState.ROLLED_BACK)
        # Revision should still be 1
        rev = self.conn.execute(
            "SELECT revision FROM cases WHERE id='c1'"
        ).fetchone()[0]
        self.assertEqual(rev, 1)

    def test_multiple_bumps_in_single_uow(self):
        """Two sequential bumps in one transaction must work."""
        _insert_case(self.conn)
        with UnitOfWork(self.conn) as uow:
            rev2 = _bump_case_revision(uow.conn, "c1", expected_revision=1)
            self.assertEqual(rev2, 2)
            rev3 = _bump_case_revision(uow.conn, "c1", expected_revision=2)
            self.assertEqual(rev3, 3)
        rev = self.conn.execute(
            "SELECT revision FROM cases WHERE id='c1'"
        ).fetchone()[0]
        self.assertEqual(rev, 3)


class TestConcurrentWrites(unittest.TestCase):
    """Two threads attempting to bump the same case at the same expected
    revision — exactly one must succeed, the other must see
    RevisionConflictError."""

    def setUp(self):
        self.conn = _fresh_conn()
        _insert_case(self.conn)

    def tearDown(self):
        self.conn.close()

    def test_concurrent_bumps_exactly_one_succeeds(self):
        """Two threads, same expected_revision, only one wins.
        
        Uses a shared in-memory DB (URI mode) so both thread connections
        see the same database.  Each thread opens its own connection
        to the same shared memory DB to simulate concurrent access.
        """
        # Use a single temporary file DB so both threads share state
        fd, path = tempfile.mkstemp(suffix='.db')
        os.close(fd)
        try:
            # Set up the DB with one case
            setup_conn = sqlite3.connect(path)
            setup_conn.execute("PRAGMA foreign_keys = ON")
            setup_conn.execute("PRAGMA journal_mode = WAL")  # needed for concurrent access
            setup_conn.executescript(SCHEMA_SQL)
            _insert_case(setup_conn)
            setup_conn.commit()
            setup_conn.close()

            results: dict[str, str] = {}

            def worker(name: str) -> None:
                thread_conn = sqlite3.connect(path)
                thread_conn.execute("PRAGMA foreign_keys = ON")
                try:
                    with UnitOfWork(thread_conn) as uow:
                        _bump_case_revision(uow.conn, "c1", expected_revision=1)
                    results[name] = "committed"
                except RevisionConflictError:
                    results[name] = "conflict"
                except Exception as e:
                    results[name] = f"error:{e}"
                finally:
                    thread_conn.close()

            t1 = threading.Thread(target=worker, args=("A",))
            t2 = threading.Thread(target=worker, args=("B",))
            t1.start()
            t2.start()
            t1.join()
            t2.join()

            winners = sum(1 for v in results.values() if v == "committed")
            conflicts = sum(1 for v in results.values() if v == "conflict")
            self.assertEqual(winners, 1, f"Expected 1 winner, got results={results}")
            self.assertEqual(conflicts, 1, f"Expected 1 conflict, got results={results}")
        finally:
            os.unlink(path)


class TestVerifyCaseExists(unittest.TestCase):

    def setUp(self):
        self.conn = _fresh_conn()

    def tearDown(self):
        self.conn.close()

    def test_existing_case_returns_true(self):
        _insert_case(self.conn)
        self.assertTrue(_verify_case_exists(self.conn, "c1"))

    def test_non_existing_case_returns_false(self):
        self.assertFalse(_verify_case_exists(self.conn, "ghost"))

    def test_tombstoned_case_returns_false(self):
        _insert_case(self.conn)
        self.conn.execute("UPDATE cases SET is_deleted=1 WHERE id='c1'")
        self.assertFalse(_verify_case_exists(self.conn, "c1"))


if __name__ == "__main__":
    unittest.main()
