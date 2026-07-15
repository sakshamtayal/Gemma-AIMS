# Transaction Manager Implementation Plan

> **For Hermes:** Use the subagent-driven-development skill to implement this plan task-by-task.

**Goal:** Establish an explicit, robust, and dependency-free Unit of Work (UOW) transaction boundary to coordinate atomic operations on the SQLite connection.

**Architecture:** A context-managed Transaction Manager (Unit of Work) wrapping standard `sqlite3` connection transaction controls. It ensures all child table operations, event writes, and audit logs are committed atomically, with immediate rollback of partially completed writes on any operational or database exception.

**Tech Stack:** Python 3.11+ standard library `sqlite3` and `contextlib`.

---

## 1. Atomic Implementation Checklist

*   **Task 4.1: Establish Transaction Manager File Infrastructure**
    *   Create base transaction manager modules and skeleton exception mappings.
    *   Setup test harness and verify imports.
*   **Task 4.2: Define transaction interface & UnitOfWork protocol**
    *   Specify public `UnitOfWork` context manager interface with `begin`, `commit`, and `rollback` capabilities.
*   **Task 4.3: Implement connection-binding and active flag tracking**
    *   Provide states tracking whether a transaction is active, closed, or aborted to prevent double-commit or double-rollback.
*   **Task 4.4: Implement standard context manager behavior**
    *   Define `__enter__` to initiate transaction and `__exit__` to handle auto-commit on success and auto-rollback on exception.
*   **Task 4.5: Establish strict non-nesting / nested transaction policies**
    *   Raise `TransactionError` if an attempt is made to open a transaction context from within an already active transaction context (no nested write transactions on the same connection).
*   **Task 4.6: Implement explicit transaction control methods**
    *   Provide explicit `.commit()` and `.rollback()` methods for manual control inside a block, raising exceptions if the transaction is inactive.
*   **Task 4.7: Implement robust exception translation**
    *   Ensure any low-level `sqlite3` operational, database, or constraint exceptions occurring during transaction lifecycle are caught, rolled back, and re-raised as `packages.database.exceptions.TransactionError`.

---

## 2. Files to Create

*   Create: `packages/database/transaction.py` (The Unit of Work & Transaction Manager implementation)
*   Modify: `packages/database/__init__.py` (Re-export the public Unit of Work protocol/class and transaction exceptions)
*   Create: `packages/database/tests/test_transaction.py` (Transactional lifecycle, exception, and rollback test suite)

---

## 3. Tests Required

*   `test_transaction_commits_clean_insert`: Asserts that write statements executed inside a standard `with UnitOfWork(conn):` block survive across the transaction boundary and are queryable.
*   `test_transaction_rolls_back_on_any_exception`: Asserts that if an exception is raised inside the transaction block, all modified or inserted rows are completely rolled back and cannot be found in the database.
*   `test_explicit_commit_inside_block`: Verifies that calling `.commit()` manually inside a transaction block succeeds, makes changes immediately visible, and ignores redundant auto-commits on exit.
*   `test_explicit_rollback_allows_safe_aborts`: Verifies that calling `.rollback()` manually inside a transaction block rolls back changes, disables further write operations, and exits cleanly.
*   `test_nested_transaction_attempt_raises_transaction_error`: Tests that attempting to use `with parent_uow:` followed by `with child_uow:` or a re-entrant `with parent_uow:` on the same active connection raises `TransactionError`.
*   `test_operations_outside_transaction_untracked`: Asserts that changes made outside `UnitOfWork` blocks are either blocked by isolation, or that `UnitOfWork` ignores pre-existing uncommitted states.
*   `test_sqlite3_exception_translation`: Simulates raw `sqlite3.DatabaseError` / `sqlite3.OperationalError` during commit, asserting it gets caught, rolls back connection state, and raises `packages.database.exceptions.TransactionError`.

---

## 4. Expected Completion Criteria

*   Every database state change is captured inside an explicit context manager: `with UnitOfWork(connection) as uow:`.
*   The transaction manager uses `sqlite3` connection semantics (`BEGIN IMMEDIATE` / `COMMIT` / `ROLLBACK`) directly.
*   Under no circumstances do partial modifications survive an unhandled exception or an explicit rollback within a block.
*   Re-entrant or nested transaction attempts are blocked at the application interface level with `TransactionError` to prevent silent lockups or partial transaction leaks in SQLite WAL mode.
*   The entire suite under `packages/database/tests/test_transaction.py` passes cleanly with no external dependencies outside packages/domain and the Python standard library.
