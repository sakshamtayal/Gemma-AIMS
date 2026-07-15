# Analysis Report: Concurrency and UnitOfWork Alignment

## Summary of Findings
1. **State Casing Alignment**: There are 9 instances across `test_concurrency.py` and `test_transaction.py` where the case state is inserted as `'open'` (lowercase) instead of `'Open'` (Title Case). These cause 19 tests to fail with `sqlite3.IntegrityError: CHECK constraint failed: state IN (...)`.
2. **Public API Exports**: The classes `UnitOfWork`, `TransactionState` and functions `bump_case_revision`, `verify_case_exists` must be imported in `packages/database/__init__.py` and added to its `__all__` list (currently already present in the active workspace).
3. **Public API Exports Test**: In `packages/database/tests/test_interfaces.py`, the `expected` exports set needs to include the 4 new elements, and the length check assertion must expect `14` exports instead of `10` (currently already present in the active workspace).
4. **Dependency Boundary**: In `packages/database/tests/test_dependencies.py`, the `"tempfile"` module must be added to the `STDLIB_MODULES` set to permit standard library usage of tempfiles in database/concurrency code (currently already present in the active workspace).
5. **Docstring/Comments Resolution**: The docstrings and comments in `packages/database/transaction.py` incorrectly claim that database query exceptions arising from the transaction body are wrapped in `TransactionError`. In reality, they propagate unwrapped (re-raised unchanged) to allow callers to inspect specific sqlite3 error subclasses, whereas only lifecycle commands (`BEGIN IMMEDIATE`, `COMMIT`, `ROLLBACK`) are wrapped in `TransactionError`.

---

## Detailed Investigation

### 1. State Casing Alignment
In SQLite, a `CHECK` constraint restricts case states to Title Case values (`'Open'`, `'Intake'`, `'Researching'`, `'Planning'`, `'Drafting'`, `'Review'`, `'Closed'`, `'Escalated'`, `'Archived'`). Several tests attempt to insert `'open'` which violates this check constraint, resulting in test errors.

#### Violating files and lines:
- **`packages/database/tests/test_concurrency.py`**
  - **Line 34** (in helper `_insert_case`):
    ```python
    "VALUES (?, 'u', 'IN-DL', 'en', 'standard_3yr', 'open', "
    ```
    *Proposed Fix*: Change `'open'` to `'Open'`.

- **`packages/database/tests/test_transaction.py`**
  - **Line 40** (in `test_transaction_commits_clean_insert`):
    ```python
    "'open', '2026-07-15', '2026-07-15')"
    ```
  - **Line 62** (in `test_transaction_rolls_back_on_any_exception`):
    ```python
    "'open', '2026-07-15', '2026-07-15')"
    ```
  - **Line 84** (in `test_explicit_commit_inside_block`):
    ```python
    "'open', '2026-07-15', '2026-07-15')"
    ```
  - **Line 109** (in `test_explicit_rollback_allows_safe_aborts`):
    ```python
    "'open', '2026-07-15', '2026-07-15')"
    ```
  - **Line 151** (in `test_operations_outside_transaction_untracked`):
    ```python
    "'open', '2026-07-15', '2026-07-15')"
    ```
  - **Line 176** (in `test_sqlite3_exception_translation`):
    ```python
    "'open', '2026-07-15', '2026-07-15')"
    ```
  - **Line 185** (in `test_sqlite3_exception_translation` - second insert):
    ```python
    "'open', '2026-07-15', '2026-07-15')"
    ```
  - **Line 203** (in `test_commit_failure_raises_transaction_error`):
    ```python
    "'open', '2026-07-15', '2026-07-15')"
    ```
    *Proposed Fix*: Change all of the above from `'open'` to `'Open'`.

---

### 2. Public API Exports
To export the 4 new items, `packages/database/__init__.py` should import and declare them in `__all__`.

#### Proposed Diff for `packages/database/__init__.py`:
```diff
@@ -29,6 +29,8 @@
     TransactionError,
     MigrationError,
 )
+from packages.database.transaction import UnitOfWork, TransactionState
+from packages.database.concurrency import bump_case_revision, verify_case_exists
 
 __all__ = [
     "CaseRepository",
@@ -36,6 +38,10 @@
     "CorpusRepository",
     "EventRepository",
     "AuditEventRepository",
+    "UnitOfWork",
+    "TransactionState",
+    "bump_case_revision",
+    "verify_case_exists",
     "DatabaseException",
     "DatabaseConnectionError",
     "QueryError",
```
*(This is already present in the active workspace's modified file state)*.

---

### 3. Public API Exports Test
The test file `packages/database/tests/test_interfaces.py` verifies the exact exports match. It should expect the 4 exports and assert the length is `14` instead of `10`.

#### Proposed Diff for `packages/database/tests/test_interfaces.py`:
```diff
@@ -76,7 +76,7 @@
     """The public API must match exactly — no extras, no omissions."""
 
     def test_all_exports_match_protocols(self):
-        """__init__.py must export exactly the 5 protocols + 5 exceptions."""
+        """__init__.py must export the 5 protocols + 5 exceptions + UOW + state + concurrency."""
         from packages.database import __all__
         expected = {
             "CaseRepository",
@@ -84,6 +84,10 @@
             "CorpusRepository",
             "EventRepository",
             "AuditEventRepository",
+            "UnitOfWork",
+            "TransactionState",
+            "bump_case_revision",
+            "verify_case_exists",
             "DatabaseException",
             "DatabaseConnectionError",
             "QueryError",
@@ -91,7 +95,7 @@
             "MigrationError",
         }
         self.assertEqual(set(__all__), expected)
-        self.assertEqual(len(__all__), 10)
+        self.assertEqual(len(__all__), 14)
```
*(This is already present in the active workspace's modified file state)*.

---

### 4. Dependency Boundary
`packages/database/tests/test_dependencies.py` restricts imported modules to a whitelist. To allow `tempfile` (which is used in `test_concurrency.py` for WAL mode testing of file-based sqlite3 databases), `"tempfile"` must be added to the whitelist set.

#### Proposed Diff for `packages/database/tests/test_dependencies.py`:
```diff
@@ -20,7 +20,7 @@
 STDLIB_MODULES = {
     "abc", "ast", "asyncio", "base64", "collections", "contextlib",
     "copy", "dataclasses", "datetime", "enum", "functools", "hashlib",
     "inspect", "io", "itertools", "json", "logging", "os", "pathlib", "re",
-    "sqlite3", "struct", "subprocess", "sys", "threading", "time",
+    "sqlite3", "struct", "subprocess", "sys", "tempfile", "threading", "time",
     "tomllib", "types", "typing", "typing_extensions", "unittest", "uuid", "warnings", "zoneinfo",
 }
```
*(This is already present in the active workspace's modified file state)*.

---

### 5. Docstring/Comments Resolution
In `packages/database/transaction.py`, there is a mismatch between what the docstrings and inline comments document versus what the code implements and what unit tests assert.

#### Current Contradictions:
1. **Module Docstring (Lines 14-15)**:
   > "Any sqlite3 operational/database error during the transaction body is caught, rolled back, and re-raised as TransactionError."
2. **`UnitOfWork` Class Docstring (Lines 49-51)**:
   > "On exception inside the block, all changes are rolled back and the exception propagates (wrapped in TransactionError if it was a sqlite3 operational error, otherwise re-raised unchanged)."
3. **`UnitOfWork.__exit__` Inline Comment (Lines 137-141)**:
   > "If the exception was a sqlite3 operational error, wrap it. Other exceptions ... propagate unchanged ... if exc_type is not None and issubclass(exc_type, sqlite3.Error): return False # let the original sqlite error propagate"

The code in `__exit__` actually returns `False` for sqlite3 exceptions, which lets the python interpreter propagate them *unwrapped* to the caller. This allows callers to inspect the exact type of sqlite3 error (e.g. `sqlite3.IntegrityError` or `sqlite3.OperationalError`).

#### Correct Behavior:
- **Transaction Body Exceptions**: SQLite and other query exceptions raised during the block's execution must propagate **unwrapped**.
- **Transaction Lifecycle Exceptions**: Failures occurring during explicit/automatic control commands (`BEGIN IMMEDIATE` in `__enter__`, `COMMIT` in `commit()` or `__exit__`, `ROLLBACK` in `rollback()` or `__exit__`) are wrapped and raised as `TransactionError`.

#### Proposed Docstring/Comment Changes:
1. **Module Docstring (Lines 14-15)**:
   ```python
   # BEFORE
   - Any sqlite3 operational/database error during the transaction body
     is caught, rolled back, and re-raised as TransactionError.
   
   # AFTER
   - Exceptions arising from queries in the transaction body propagate
     unwrapped, while lifecycle command failures are wrapped as TransactionError.
   ```

2. **`UnitOfWork` Class Docstring (Lines 49-51)**:
   ```python
   # BEFORE
   On exception inside the block, all changes are rolled back and the
   exception propagates (wrapped in TransactionError if it was a
   sqlite3 operational error, otherwise re-raised unchanged).
   
   # AFTER
   On exception inside the block, all changes are rolled back and the
   original exception propagates unwrapped. Failures in transaction
   lifecycle commands (BEGIN, COMMIT, ROLLBACK) raise TransactionError.
   ```

3. **`UnitOfWork.__exit__` Inline Comments (Lines 137-141)**:
   ```python
   # BEFORE
   # If the exception was a sqlite3 operational error, wrap it.
   # Other exceptions (domain errors, ValueError, etc.) propagate
   # unchanged so callers can catch them by type.
   if exc_type is not None and issubclass(exc_type, sqlite3.Error):
       return False  # let the original sqlite error propagate
   
   # AFTER
   # Exceptions arising from the transaction body propagate unwrapped
   # (including sqlite3 query errors).
   if exc_type is not None and issubclass(exc_type, sqlite3.Error):
       return False  # let the original sqlite error propagate
   ```
