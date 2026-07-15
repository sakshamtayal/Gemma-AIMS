"""Optimistic concurrency enforcement for the Case aggregate.

Uses SQL-level compare-and-swap: UPDATE ... WHERE revision = ? ensures
that only one writer succeeds when multiple attempt to modify the same
Case at the same expected revision.

Architecture (from Task 5 specification):
  - The CAS predicate is: UPDATE cases SET revision = revision + 1
    WHERE case_id = ? AND revision = ?.
  - A zero-row update becomes RevisionConflictError.
  - It is never repaired by a read-then-unconditional-write sequence.
  - The caller passes the connection (inside a UnitOfWork transaction)
    and the expected revision read from the Case object.
"""

import sqlite3
from packages.domain.exceptions import RevisionConflictError


def _bump_case_revision(
    conn: sqlite3.Connection,
    case_id: str,
    expected_revision: int,
) -> int:
    """Internal atomic CAS primitive for CaseRepository implementations.

    Issues:
        UPDATE cases
           SET revision = revision + 1,
               updated_at = datetime('now')
         WHERE id = ? AND revision = ? AND is_deleted = 0

    If zero rows are affected (wrong id or revision mismatch), raises
    RevisionConflictError.  The caller must re-read the Case from the
    database and retry.

    Returns:
        The new revision number (expected_revision + 1).
    """
    cursor = conn.execute(
        "UPDATE cases "
        "SET revision = revision + 1, "
        "    updated_at = datetime('now') "
        "WHERE id = ? AND revision = ? AND is_deleted = 0",
        (case_id, expected_revision),
    )
    if cursor.rowcount == 0:
        raise RevisionConflictError(
            f"Case '{case_id}' revision mismatch: expected revision "
            f"{expected_revision}, but the database has a different value. "
            f"Reload the Case and retry."
        )
    return expected_revision + 1


def _verify_case_exists(conn: sqlite3.Connection, case_id: str) -> bool:
    """Internal check that a non-tombstoned case row exists without locking.

    Returns True if the case exists and is not tombstoned (is_deleted = 0).
    Raises sqlite3.OperationalError if the cases table does not exist yet
    (e.g., before migrations run).
    """
    row = conn.execute(
        "SELECT 1 FROM cases WHERE id = ? AND is_deleted = 0",
        (case_id,),
    ).fetchone()
    return row is not None
