# Original User Request

## 2026-07-15T04:00:24Z

The goal is to correct and verify the SQLite schema (`packages/database/schema.py`) and its schema tests (`packages/database/tests/test_schema.py`) to align completely with the frozen domain model (`packages/domain`) and the database contract (`packages/database/interfaces.py`).

Working directory: /home/lakshay/Desktop/projects/gemma
Integrity mode: development

## Requirements

### R1. Enum Alignment with Domain
All CHECK constraints in the database schema must exactly match the string enums defined in `packages/domain/value_objects.py` and `packages/domain/lifecycle.py`. Alternate or invented vocabularies are prohibited.

### R2. Persist All Aggregate Children
Every Case aggregate child entity (including `UserGoal`) must have a corresponding database table (e.g. `user_goals`) to ensure the entire in-memory aggregate can be reconstructed.

### R3. Idempotency and Operations Table
Implement an `operations` table in the schema to support the mandatory `idempotency_key` and exactly-once command execution required by the aggregate commit contract.

### R4. Enforce Case Tombstone Deletion
Direct SQL deletion of any Case (even childless ones) must be blocked at the database level using a `BEFORE DELETE` trigger on `cases`. Cases can only be flagged as deleted via the `is_deleted=1` tombstone path.

### R5. Complete Event and Audit Trails
Enforce append-only invariants on `case_events` and `audit_events` tables using SQLite triggers that reject `UPDATE` and `DELETE`. The `case_events` table must contain the canonical encrypted payload, payload digest, and schema version.

### R6. Facts Correction Lineage Representation
The database schema must represent fact corrections without relying on a `superseded_by_id` column that cannot be populated from the frozen `Case.correct_fact()` domain aggregate methods. Let the agent team decide the best SQL representation matching the aggregate lifecycle.

## Acceptance Criteria

### Schema Invariants & Constraints
- [ ] Database contains tables for all Case children including `user_goals` and `operations`.
- [ ] CHECK constraints match domain enums exactly.
- [ ] Database triggers raise SQLite errors on any DELETE/UPDATE on `audit_events` or `case_events`.
- [ ] BEFORE DELETE trigger on `cases` blocks SQL deletes.
- [ ] Schema tests verify enum checks, trigger rejections, and JSON payloads.
- [ ] The command `python -m unittest packages.database.tests.test_schema -v` passes cleanly.

## Follow-up — 2026-07-15T02:45:47Z

The goal is to correct and verify the database schema (`packages/database/schema.py`) and implement a forward-only schema migration runner (`packages/database/migrations/`) with complete validation, aligning all components with the frozen domain model (`packages/domain`) and the database contract (`packages/database/interfaces.py`).

Working directory: /home/lakshay/Desktop/projects/gemma
Integrity mode: development

## Requirements

### R1. Schema Compliance (Milestone 1A/Task 2 Alignment)
The schema defined in `packages/database/schema.py` must contain:
1. Exact enum CHECK constraints matching the frozen domain model (e.g. `Jurisdiction`, `RetentionState`, `CaseState` with proper casing).
2. The `user_goals`, `operations`, and `strategy_citations` tables.
3. Triggers blocking updates/deletes on `case_events` and `audit_events`, and blocking direct deletes on `cases`.
4. Event payload digest and event schema version support.
5. Corrections represented via the dedicated `fact_corrections` table with a unique `(case_id, fact_id)` constraint (superseded_by_id must not be used on the `facts` table).

### R2. Migration Metadata & Checksum
1. Track migrations in a table named `schema_migrations` containing `version` (INTEGER PRIMARY KEY), `checksum` (TEXT NOT NULL), and `applied_at` (TEXT NOT NULL).
2. The checksum stored in `schema_migrations` must be a SHA256 hash of the migration script contents / SCHEMA_SQL.
3. Use SQLite's native `PRAGMA user_version` as the canonical migration state.
4. Every migration must be applied atomically inside a single transaction.

### R3. Migration Registry & Runner Validation
The runner must validate:
1. Migration versions are contiguous, positive integers starting from 1 (no gaps or duplicates).
2. If `PRAGMA user_version` exceeds the highest registered migration version, raise a `MigrationError`.
3. If the database `user_version` is 0 but target schema tables exist, raise a `MigrationError` to prevent unmanaged execution.
4. Execution of the runner must be idempotent (zero operations performed if up-to-date).

## Acceptance Criteria

### Schema and Migration
- [ ] Database contains tables for all Case children including `user_goals` and `operations`.
- [ ] Triggers and CHECK constraints enforce enums, tombstoning, and append-only event invariants.
- [ ] Running `migrate(conn)` on a fresh connection executes `v001_initial.py`, creates all 14 tables, advances `PRAGMA user_version` to 1, and inserts a log row in `schema_migrations` with the correct SHA256 checksum of the schema.
- [ ] Re-running `migrate(conn)` returns an empty list and performs no DDL changes (idempotency).
- [ ] If `PRAGMA user_version` is manually set to 2 (exceeding maximum registered 1), `migrate(conn)` raises `MigrationError`.
- [ ] If `cases` table exists but `user_version` is 0, `migrate(conn)` raises `MigrationError`.
- [ ] Running `python -m unittest discover -s packages/database/tests -p "test_*.py" -v` passes cleanly with all tests green.

## Follow-up — 2026-07-15T03:26:51Z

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

