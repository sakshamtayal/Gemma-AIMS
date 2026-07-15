"""Transaction Manager (Unit of Work) for atomic SQLite operations.

Architecture (from Task 4 specification):
  - Context-managed UnitOfWork wraps a sqlite3.Connection.
  - Transaction lifecycle: NEW → ACTIVE → COMMITTED | ROLLED_BACK.
  - BEGIN IMMEDIATE acquires a write lock at start (not deferred).
  - Auto-commit on clean exit, auto-rollback on exception.
  - Explicit .commit() / .rollback() for manual control inside the block.
  - Re-entrant / nested UnitOfWork on the SAME connection is forbidden
    (SQLite does not support nested write transactions; re-entering would
    either deadlock or silently share the outer transaction).
  - A completed UnitOfWork cannot be reused.
  - If BEGIN, COMMIT, or ROLLBACK transaction lifecycle control commands fail, we raise TransactionError.
  - Database/query exceptions arising during the transaction body propagate directly (unwrapped) to the caller.
"""

import sqlite3
from enum import Enum
from typing import Optional
from packages.database.exceptions import TransactionError


class TransactionState(str, Enum):
    """Explicit lifecycle states for UnitOfWork."""
    NEW = "new"            # created, not yet entered
    ACTIVE = "active"      # __enter__ called, BEGIN IMMEDIATE issued
    COMMITTED = "committed"   # commit succeeded, transaction closed
    ROLLED_BACK = "rolled_back"  # rollback issued, transaction closed


# Module-level registry of (connection_id) → active UnitOfWork.
# This is the only safe way to detect nested/re-entrant use of the SAME
# connection across independently constructed UnitOfWork instances without
# requiring the caller to coordinate.
_ACTIVE_UOWS: dict[int, "UnitOfWork"] = {}


class UnitOfWork:
    """Context-managed atomic transaction around a sqlite3.Connection.

    Usage:

        with UnitOfWork(conn) as uow:
            uow.conn.execute("INSERT INTO cases ...")
            uow.conn.execute("INSERT INTO facts ...")
            # auto-commit on clean exit

    On exception inside the block, all changes are rolled back and the
    exception propagates directly (unwrapped) to the caller. Transaction
    lifecycle control commands (BEGIN, COMMIT, ROLLBACK) are wrapped and
    raised as TransactionError.

    Re-entrant / nested use of UnitOfWork on the SAME connection raises
    TransactionError.  SQLite does not support nested write transactions;
    allowing nesting would either deadlock or silently share state.

    A completed UnitOfWork cannot be reused — entering again after COMMIT
    or ROLLBACK raises TransactionError.
    """

    def __init__(self, conn: sqlite3.Connection):
        if not isinstance(conn, sqlite3.Connection):
            raise TransactionError(
                f"UnitOfWork requires a sqlite3.Connection, got {type(conn).__name__}."
            )
        self._conn = conn
        self._state = TransactionState.NEW

    # ── Properties ───────────────────────────────────────────────────────

    @property
    def conn(self) -> sqlite3.Connection:
        """Return the transaction connection while this UnitOfWork is active.

        A terminal UnitOfWork must not provide a path for starting an
        untracked implicit SQLite transaction after its commit or rollback.
        Callers that need a new transaction must create a new UnitOfWork.
        """
        if self._state != TransactionState.ACTIVE:
            raise TransactionError(
                f"Cannot access transaction connection: UnitOfWork is in "
                f"state {self._state.value}, not ACTIVE."
            )
        return self._conn

    @property
    def state(self) -> TransactionState:
        return self._state

    @property
    def is_active(self) -> bool:
        return self._state == TransactionState.ACTIVE

    @property
    def is_completed(self) -> bool:
        return self._state in (TransactionState.COMMITTED, TransactionState.ROLLED_BACK)

    # ── Context manager ──────────────────────────────────────────────────

    def __enter__(self) -> "UnitOfWork":
        if self._state == TransactionState.ACTIVE:
            raise TransactionError(
                "UnitOfWork.__enter__ called on an already-active transaction. "
                "Cannot re-enter an active UnitOfWork."
            )
        if self.is_completed:
            raise TransactionError(
                f"UnitOfWork is in terminal state {self._state.value} and "
                f"cannot be reused.  Create a new UnitOfWork instead."
            )

        conn_id = id(self._conn)
        existing = _ACTIVE_UOWS.get(conn_id)
        if existing is not None and existing is not self:
            raise TransactionError(
                "Nested UnitOfWork detected: another UnitOfWork is already "
                "active on this connection.  SQLite does not support nested "
                "write transactions."
            )

        try:
            self._conn.execute("BEGIN IMMEDIATE")
        except sqlite3.Error as e:
            # Could not acquire the write lock — propagate as TransactionError
            raise TransactionError(
                f"Failed to BEGIN IMMEDIATE transaction: {e}"
            ) from e

        _ACTIVE_UOWS[conn_id] = self
        self._state = TransactionState.ACTIVE
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self._state != TransactionState.ACTIVE:
            # If we never entered, or already committed/rolled back via
            # explicit methods, there's nothing to do on exit.
            return False

        conn_id = id(self._conn)
        try:
            if exc_type is None:
                # Clean exit — auto-commit
                self._commit_internal()
            else:
                # Exception inside the block — auto-rollback
                self._rollback_internal()
                # Database/query exceptions arising during the transaction body
                # propagate directly (unwrapped) to the caller, while transaction
                # lifecycle control commands (BEGIN, COMMIT, ROLLBACK) are wrapped
                # and raised as TransactionError.
                if exc_type is not None and issubclass(exc_type, sqlite3.Error):
                    return False  # let the original sqlite error propagate
        finally:
            _ACTIVE_UOWS.pop(conn_id, None)

        return False  # never suppress exceptions

    # ── Explicit control ─────────────────────────────────────────────────

    def commit(self) -> None:
        """Manually commit the transaction.

        After this call, the UnitOfWork is in COMMITTED state and further
        writes are forbidden.  The context manager exit will be a no-op.
        """
        if self._state != TransactionState.ACTIVE:
            raise TransactionError(
                f"Cannot commit: UnitOfWork is in state {self._state.value}, "
                f"not ACTIVE."
            )
        self._commit_internal()
        _ACTIVE_UOWS.pop(id(self._conn), None)

    def rollback(self) -> None:
        """Manually roll back the transaction.

        After this call, the UnitOfWork is in ROLLED_BACK state and further
        writes are forbidden.  The context manager exit will be a no-op.
        """
        if self._state != TransactionState.ACTIVE:
            raise TransactionError(
                f"Cannot rollback: UnitOfWork is in state {self._state.value}, "
                f"not ACTIVE."
            )
        self._rollback_internal()
        _ACTIVE_UOWS.pop(id(self._conn), None)

    # ── Internals ────────────────────────────────────────────────────────

    def _commit_internal(self) -> None:
        """Issue COMMIT.  On failure, attempt ROLLBACK and raise."""
        try:
            self._conn.commit()
        except sqlite3.Error as e:
            # Commit failed — best-effort rollback to release the lock
            try:
                self._conn.rollback()
            except sqlite3.Error:
                pass  # swallow secondary failure; primary error is the commit
            self._state = TransactionState.ROLLED_BACK
            raise TransactionError(
                f"COMMIT failed and was rolled back: {e}"
            ) from e
        self._state = TransactionState.COMMITTED

    def _rollback_internal(self) -> None:
        """Issue ROLLBACK.  On failure, mark as rolled_back anyway and raise."""
        try:
            self._conn.rollback()
        except sqlite3.Error as e:
            self._state = TransactionState.ROLLED_BACK
            raise TransactionError(
                f"ROLLBACK failed: {e}"
            ) from e
        self._state = TransactionState.ROLLED_BACK
