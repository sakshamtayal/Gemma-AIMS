# Concurrency and UnitOfWork Alignment Analysis Report

## Summary of Findings
1. **State Casing Alignment**: A total of 9 lines in `packages/database/tests/test_concurrency.py` and `packages/database/tests/test_transaction.py` insert cases using the lowercase state `'open'`, which violates the SQLite table constraint `state IN ('Open', ...)`. These must be changed to Title Case `'Open'`.
2. **Public API Exports**: `packages/database/__init__.py` must import `UnitOfWork` and `TransactionState` from `.transaction`, and `bump_case_revision` and `verify_case_exists` from `.concurrency`. It must export all four in its `__all__` list.
3. **Public API Exports Test**: `packages/database/tests/test_interfaces.py` must include the 4 new public API exports in the expected set inside `test_all_exports_match_protocols` and update the expected count from `10` to `14`.
4. **Dependency Boundary**: `packages/database/tests/test_dependencies.py` must add `"tempfile"` to the `STDLIB_MODULES` set to permit its import by `test_concurrency.py`.
5. **Docstring/Comments Contradiction**: `packages/database/transaction.py` docstrings and `UnitOfWork.__exit__` internal comments incorrectly state that transaction body query exceptions are wrapped in `TransactionError`. The actual code allows body exceptions to propagate unwrapped (which is the correct design so callers can catch specific sqlite/domain exceptions). Only transaction lifecycle exceptions (BEGIN, COMMIT, ROLLBACK) are wrapped as `TransactionError`. The documentation and comments must be updated to resolve this contradiction.

---

## 1. State Casing Alignment

### Observation
The SQLite schema `SCHEMA_SQL` in `packages/database/schema.py` defines a CHECK constraint on the `cases.state` column:
```sql
41:                      CHECK (state IN ('Open', 'Intake', 'Researching', 'Planning',
42:                                       'Drafting', 'Review', 'Closed', 'Escalated', 'Archived')),
```
Inserting a state in lowercase, e.g. `'open'`, triggers a `sqlite3.IntegrityError: CHECK constraint failed`.

The following 9 lines in the test suites violate this constraint by attempting to insert `'open'`:

#### In `packages/database/tests/test_concurrency.py`:
- **Line 34**:
  ```python
  34:         "VALUES (?, 'u', 'IN-DL', 'en', 'standard_3yr', 'open', "
  ```

#### In `packages/database/tests/test_transaction.py`:
- **Line 40** (in `TestTransactionCommitsCleanInsert.test_transaction_commits_clean_insert`):
  ```python
  40:                 "'open', '2026-07-15', '2026-07-15')"
  ```
- **Line 62** (in `TestTransactionRollsBackOnException.test_transaction_rolls_back_on_any_exception`):
  ```python
  62:                     "'open', '2026-07-15', '2026-07-15')"
  ```
- **Line 84** (in `TestExplicitCommitInsideBlock.test_explicit_commit_inside_block`):
  ```python
  84:                 "'open', '2026-07-15', '2026-07-15')"
  ```
- **Line 109** (in `TestExplicitRollbackInsideBlock.test_explicit_rollback_allows_safe_aborts`):
  ```python
  109:                 "'open', '2026-07-15', '2026-07-15')"
  ```
- **Line 151** (in `TestOperationsOutsideTransactionUntracked.test_operations_outside_transaction_untracked`):
  ```python
  151:             "'open', '2026-07-15', '2026-07-15')"
  ```
- **Line 176** (in `TestSqlite3ExceptionTranslation.test_sqlite3_exception_translation`):
  ```python
  176:                 "'open', '2026-07-15', '2026-07-15')"
  ```
- **Line 185** (in `TestSqlite3ExceptionTranslation.test_sqlite3_exception_translation`):
  ```python
  185:                     "'open', '2026-07-15', '2026-07-15')"
  ```
- **Line 203** (in `TestSqlite3ExceptionTranslation.test_commit_failure_raises_transaction_error`):
  ```python
  203:                     "'open', '2026-07-15', '2026-07-15')"
  ```

### Proposed Resolution
Update all 9 instances of `'open'` to `'Open'` in the test files.

---

## 2. Public API Exports

### Observation
Currently, `packages/database/__init__.py` exposes 10 objects: 5 repository protocols and 5 exception classes.
To support transaction-managed workflows, it must export four new items:
- `UnitOfWork` (class)
- `TransactionState` (enum)
- `bump_case_revision` (function)
- `verify_case_exists` (function)

### Proposed Resolution
Modify `packages/database/__init__.py` to import and export these objects as follows:

```python
# In packages/database/__init__.py

# Add imports:
from packages.database.transaction import UnitOfWork, TransactionState
from packages.database.concurrency import bump_case_revision, verify_case_exists

# Add to __all__:
__all__ = [
    "CaseRepository",
    "SessionRepository",
    "CorpusRepository",
    "EventRepository",
    "AuditEventRepository",
    "UnitOfWork",
    "TransactionState",
    "bump_case_revision",
    "verify_case_exists",
    "DatabaseException",
    "DatabaseConnectionError",
    "QueryError",
    "TransactionError",
    "MigrationError",
]
```

---

## 3. Public API Exports Test

### Observation
The test file `packages/database/tests/test_interfaces.py` enforces the exact list of public exports in `TestPublicAPI.test_all_exports_match_protocols`:
```python
    def test_all_exports_match_protocols(self):
        """__init__.py must export exactly the 5 protocols + 5 exceptions."""
        from packages.database import __all__
        expected = {
            "CaseRepository",
            "SessionRepository",
            "CorpusRepository",
            "EventRepository",
            "AuditEventRepository",
            "DatabaseException",
            "DatabaseConnectionError",
            "QueryError",
            "TransactionError",
            "MigrationError",
        }
        self.assertEqual(set(__all__), expected)
        self.assertEqual(len(__all__), 10)
```

### Proposed Resolution
Modify the expected set and the length assertion in `packages/database/tests/test_interfaces.py` to match the new exports:

```python
    def test_all_exports_match_protocols(self):
        """__init__.py must export the 5 protocols + 5 exceptions + UOW + state + concurrency."""
        from packages.database import __all__
        expected = {
            "CaseRepository",
            "SessionRepository",
            "CorpusRepository",
            "EventRepository",
            "AuditEventRepository",
            "UnitOfWork",
            "TransactionState",
            "bump_case_revision",
            "verify_case_exists",
            "DatabaseException",
            "DatabaseConnectionError",
            "QueryError",
            "TransactionError",
            "MigrationError",
        }
        self.assertEqual(set(__all__), expected)
        self.assertEqual(len(__all__), 14)
```

---

## 4. Dependency Boundary

### Observation
The dependency boundary checking test at `packages/database/tests/test_dependencies.py` verifies imports statically using Python's AST parser. It only permits imports of standard library modules present in the `STDLIB_MODULES` set.
Since `packages/database/tests/test_concurrency.py` imports `tempfile`, this test will fail unless `"tempfile"` is allowed.

### Proposed Resolution
Add `"tempfile"` to the `STDLIB_MODULES` set in `packages/database/tests/test_dependencies.py` at line 24:

```python
STDLIB_MODULES = {
    "abc", "ast", "asyncio", "base64", "collections", "contextlib",
    "copy", "dataclasses", "datetime", "enum", "functools", "hashlib",
    "inspect", "io", "itertools", "json", "logging", "os", "pathlib", "re",
    "sqlite3", "struct", "subprocess", "sys", "tempfile", "threading", "time",
    "tomllib", "types", "typing", "typing_extensions", "unittest", "uuid", "warnings", "zoneinfo",
}
```

---

## 5. Docstring/Comments

### Observation & Contradiction
There is a contradiction in `packages/database/transaction.py` between the documentation and the implementation:

1. **Module Docstring (Lines 14-15)**:
   > "Any sqlite3 operational/database error during the transaction body is caught, rolled back, and re-raised as TransactionError."
2. **Class Docstring (Lines 49-51)**:
   > "On exception inside the block, all changes are rolled back and the exception propagates (wrapped in TransactionError if it was a sqlite3 operational error, otherwise re-raised unchanged)."
3. **`__exit__` Comments (Lines 137-141)**:
   > "# If the exception was a sqlite3 operational error, wrap it.
   > # Other exceptions (domain errors, ValueError, etc.) propagate unchanged so callers can catch them by type."

In contradiction to these docstrings and comments, the actual implementation of `__exit__` in `packages/database/transaction.py` does **not** wrap any exceptions originating from the transaction body. It merely rolls back the transaction and lets all exceptions (including all `sqlite3.Error` subtypes) propagate **unwrapped**:
```python
134:             else:
135:                 # Exception inside the block — auto-rollback
136:                 self._rollback_internal()
...
140:                 if exc_type is not None and issubclass(exc_type, sqlite3.Error):
141:                     return False  # let the original sqlite error propagate
```
Line 140-141 returns `False`, which allows the original sqlite exception (e.g. `sqlite3.IntegrityError`) to propagate unwrapped.

This behavior is verified by the test `test_sqlite3_exception_translation` in `packages/database/tests/test_transaction.py`, which expects `sqlite3.IntegrityError` to be raised directly (unwrapped).

Conversely, exceptions raised by transaction lifecycle methods (e.g., `BEGIN IMMEDIATE` in `__enter__`, `COMMIT` in `_commit_internal`, and `ROLLBACK` in `_rollback_internal`) are indeed wrapped and raised as `TransactionError`.

### Proposed Resolution
To resolve this contradiction, the documentation and internal comments must be updated to accurately describe the behavior:

1. **Module Docstring (Lines 14-15)**:
   - Change:
     ```python
     - Any sqlite3 operational/database error during the transaction body
       is caught, rolled back, and re-raised as TransactionError.
     ```
   - To:
     ```python
     - Any exception (including sqlite3.Error) occurring within the transaction
       body propagates unwrapped, while transaction lifecycle commands
       (BEGIN, COMMIT, ROLLBACK) raise TransactionError on failure.
     ```

2. **Class Docstring (Lines 49-51)**:
   - Change:
     ```python
     On exception inside the block, all changes are rolled back and the
     exception propagates (wrapped in TransactionError if it was a
     sqlite3 operational error, otherwise re-raised unchanged).
     ```
   - To:
     ```python
     On exception inside the block, all changes are rolled back and the
     exception propagates unwrapped. Transaction lifecycle commands (such as
     BEGIN IMMEDIATE, COMMIT, and ROLLBACK) raise TransactionError on failure.
     ```

3. **`UnitOfWork.__exit__` internal comments (Lines 137-141)**:
   - Clean up the redundant checking block and the incorrect comment:
     ```python
             else:
                 # Exception inside the block — auto-rollback
                 self._rollback_internal()
                 # Exceptions from the transaction body (including sqlite3.Error)
                 # propagate unwrapped so callers can catch them by type.
     ```
