# Analysis Report: Concurrency & Unit of Work Alignment

## Summary
This report analyzes database casing constraints, public exports, dependency limits, and transaction exception handling contradictions. It identifies exact lines of code violating casing rules, confirms the export patterns, and provides recommendations for resolving docstring/comment inconsistencies.

---

## 1. State Casing Alignment
The SQLite schema requires Title Case for the `state` column (e.g., `'Open'`). However, both concurrency and transaction test suites insert `'open'` in lowercase, causing `IntegrityError: CHECK constraint failed` failures.

The specific files and lines violating casing constraints:

### A. `packages/database/tests/test_concurrency.py`
* **Line 34**: Inside `_insert_case` function:
  ```python
  34:         "retention_state, state, revision, created_at, updated_at) "
  35:         "VALUES (?, 'u', 'IN-DL', 'en', 'standard_3yr', 'open', "
  ```
  * **Remedy**: Change `'open'` to `'Open'`.

### B. `packages/database/tests/test_transaction.py`
Multiple test cases use `'open'` in raw SQL inserts:
* **Line 40**: `test_transaction_commits_clean_insert`
  ```python
  40:                 "'open', '2026-07-15', '2026-07-15')"
  ```
* **Line 62**: `test_transaction_rolls_back_on_any_exception`
  ```python
  62:                     "'open', '2026-07-15', '2026-07-15')"
  ```
* **Line 84**: `test_explicit_commit_inside_block`
  ```python
  84:                 "'open', '2026-07-15', '2026-07-15')"
  ```
* **Line 109**: `test_explicit_rollback_allows_safe_aborts`
  ```python
  109:                 "'open', '2026-07-15', '2026-07-15')"
  ```
* **Line 151**: `test_operations_outside_transaction_untracked`
  ```python
  151:             "'open', '2026-07-15', '2026-07-15')"
  ```
* **Line 176**: `test_sqlite3_exception_translation`
  ```python
  176:                 "'open', '2026-07-15', '2026-07-15')"
  ```
* **Line 185**: `test_sqlite3_exception_translation`
  ```python
  185:                     "'open', '2026-07-15', '2026-07-15')"
  ```
* **Line 203**: `test_commit_failure_raises_transaction_error`
  ```python
  203:                     "'open', '2026-07-15', '2026-07-15')"
  ```
  * **Remedy**: Update all of these strings from `'open'` to `'Open'`.

---

## 2. Public API Exports
In `packages/database/__init__.py`, the exports are configured as follows:

* **Imports**:
  ```python
  32: from packages.database.transaction import UnitOfWork, TransactionState
  33: from packages.database.concurrency import bump_case_revision, verify_case_exists
  ```
* **__all__ Exports**:
  ```python
  35: __all__ = [
  ...
  41:     "UnitOfWork",
  42:     "TransactionState",
  43:     "bump_case_revision",
  44:     "verify_case_exists",
  ...
  50: ]
  ```
The setup successfully exports all four required objects (`UnitOfWork`, `TransactionState`, `bump_case_revision`, and `verify_case_exists`) into the public database module namespace.

---

## 3. Public API Exports Test
In `packages/database/tests/test_interfaces.py`, the public API expectations are defined under `TestPublicAPI.test_all_exports_match_protocols`:

* **Expected Exports Set**:
  ```python
  81:         expected = {
  82:             "CaseRepository",
  83:             "SessionRepository",
  84:             "CorpusRepository",
  85:             "EventRepository",
  86:             "AuditEventRepository",
  87:             "UnitOfWork",
  88:             "TransactionState",
  89:             "bump_case_revision",
  90:             "verify_case_exists",
  91:             "DatabaseException",
  92:             "DatabaseConnectionError",
  93:             "QueryError",
  94:             "TransactionError",
  95:             "MigrationError",
  96:         }
  97:         self.assertEqual(set(__all__), expected)
  98:         self.assertEqual(len(__all__), 14)
  ```
* **Status**: This test currently passes and verifies that the four new interfaces (`UnitOfWork`, `TransactionState`, `bump_case_revision`, and `verify_case_exists`) are included in the 14 total public package exports.

---

## 4. Dependency Boundary
In `packages/database/tests/test_dependencies.py`, the standard library modules are explicitly whitelisted in the `STDLIB_MODULES` set:

```python
20: STDLIB_MODULES = {
21:     "abc", "ast", "asyncio", "base64", "collections", "contextlib",
22:     "copy", "dataclasses", "datetime", "enum", "functools", "hashlib",
23:     "inspect", "io", "itertools", "json", "logging", "os", "pathlib", "re",
24:     "sqlite3", "struct", "subprocess", "sys", "tempfile", "threading", "time",
25:     "tomllib", "types", "typing", "typing_extensions", "unittest", "uuid", "warnings", "zoneinfo",
26: }
```
* **Status**: `tempfile` is already permitted (listed on line 24) in the allowed standard library modules set. The dependency validation suite passes.

---

## 5. Docstring/Comments Contradictions in `packages/database/transaction.py`

### A. Current Contradictions
There is a direct contradiction between how the file/class docstrings/comments describe the handling of exceptions raised during the transaction body versus how the code implements them.

1. **File-level Docstring (lines 14-15)**:
   > *"Any sqlite3 operational/database error during the transaction body is caught, rolled back, and re-raised as TransactionError."*
2. **Class-level Docstring (lines 49-51)**:
   > *"On exception inside the block, all changes are rolled back and the exception propagates (wrapped in TransactionError if it was a sqlite3 operational error, otherwise re-raised unchanged)."*
3. **Internal `UnitOfWork.__exit__` Comment (line 137)**:
   > `# If the exception was a sqlite3 operational error, wrap it.`

**Actual Implementation**:
The actual code in `UnitOfWork.__exit__` does **not** wrap any exceptions originating from the block body:
```python
140:                 if exc_type is not None and issubclass(exc_type, sqlite3.Error):
141:                     return False  # let the original sqlite error propagate
```
Returning `False` lets the exception (such as `sqlite3.IntegrityError` or `sqlite3.OperationalError`) propagate **unwrapped/unchanged**. The unittest suite explicitly asserts this behavior (`test_sqlite3_exception_translation` expects `sqlite3.IntegrityError` to raise directly).

In contrast, actual transaction lifecycle commands (`BEGIN IMMEDIATE`, `COMMIT`, `ROLLBACK`) **are** wrapped in `TransactionError`.

### B. Proposed Corrections

1. **File-level Docstring (lines 14-15)**:
   ```python
   # Replace:
   # - Any sqlite3 operational/database error during the transaction body
   #   is caught, rolled back, and re-raised as TransactionError.
   # With:
   # - Any sqlite3 operational/database error during transaction lifecycle operations
   #   (BEGIN, COMMIT, ROLLBACK) is wrapped as TransactionError. Queries running
   #   in the transaction body propagate their exceptions unwrapped.
   ```

2. **Class-level Docstring (lines 49-51)**:
   ```python
   # Replace:
   # On exception inside the block, all changes are rolled back and the
   # exception propagates (wrapped in TransactionError if it was a
   # sqlite3 operational error, otherwise re-raised unchanged).
   # With:
   # On exception inside the block, all changes are rolled back and the
   # exception propagates unwrapped (including any sqlite3.Error raised
   # during query execution). Lifecycle command errors are wrapped as
   # TransactionError.
   ```

3. **`UnitOfWork.__exit__` internal comments (lines 137-139)**:
   ```python
   # Replace:
   # # If the exception was a sqlite3 operational error, wrap it.
   # # Other exceptions (domain errors, ValueError, etc.) propagate
   # # unchanged so callers can catch them by type.
   # With:
   # # Database exceptions raised during the block body propagate unwrapped.
   # # Only transaction lifecycle exceptions (like COMMIT/ROLLBACK failure)
   # # are wrapped as TransactionError.
   ```
