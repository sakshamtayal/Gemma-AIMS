# Original User Request

## 2026-07-15T03:26:51Z

Fix state casing constraints, dependency boundary test rules, and documentation contradictions in the UnitOfWork and concurrency implementations (Tasks 4 & 5).

Working directory: /home/lakshay/Desktop/projects/gemma
Integrity mode: development

## Requirements

### R1. State Casing Alignment
Update all test database inserts in `packages/database/tests/test_concurrency.py` and `packages/database/tests/test_transaction.py` to use Title Case case state values (e.g. `'Open'`) to satisfy the case state CHECK constraint defined in the database schema.

### R2. Public API Exports and Dependencies
1. Export `UnitOfWork`, `TransactionState`, `bump_case_revision`, and `verify_case_exists` in `packages/database/__init__.py`.
2. Update `packages/database/tests/test_interfaces.py` to expect these 4 new exports in the public API test.
3. Update `packages/database/tests/test_dependencies.py` to permit the standard library module `tempfile` in the allowed standard library modules set.

### R3. Fix Docstring and Comment Contradictions
Correct the module docstring and the internal comments inside the `__exit__` method of the `UnitOfWork` class in `packages/database/transaction.py` to resolve contradictions regarding transaction body exceptions. Ensure it clearly states that database query exceptions arising during the transaction body propagate directly (unwrapped) to the caller for mapping by repositories, whereas transaction lifecycle commands (BEGIN, COMMIT, ROLLBACK) are wrapped and raised as `TransactionError`.

## Acceptance Criteria

### Test Verification
- [ ] Running `python -m unittest discover -s packages/database/tests -p "test_*.py" -v` passes cleanly with 140/140 tests green.
- [ ] No `CHECK constraint failed: state IN` errors occur.
- [ ] No dependency boundary violations are raised by `test_dependencies.py`.
- [ ] `packages/database/tests/test_interfaces.py` validates that all public exports match the intended list of 14 items.
- [ ] Docstring and comments inside `packages/database/transaction.py` accurately reflect that body query exceptions propagate unwrapped.
