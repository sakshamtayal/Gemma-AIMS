# Scope: Database Schema Updates and Migration Runner Implementation

## Architecture
- **packages/database**: Contains SQLite database implementation.
  - `schema.py`: Holds the SQL schema string (`SCHEMA_SQL`) with all 14 tables and append-only/delete-prevention triggers.
  - `migrations/`: Forward-only migration registry and runner.
    - `base.py`: Abstract base class for migrations.
    - `v001_initial.py`: Migration class that applies `SCHEMA_SQL`.
    - `__init__.py`: Registry of migrations, `migrate(conn)` runner, and validation rules.
  - `interfaces.py`: Public repository protocols.
  - `exceptions.py`: Database and migration exceptions.
- **packages/domain**: Contains frozen domain models defining valid values and lifecycle enums.

## Milestones
| # | Name | Scope | Dependencies | Status |
|---|------|-------|-------------|--------|
| 1 | Schema & Constraints Alignment | Align all schema CHECK constraints with domain enums. Add `user_goals`, `strategy_citations`, and `operations` tables. Implement direct case deletion block trigger, and append-only triggers for `case_events` and `audit_events`. Remove `superseded_by_id` and replace with `fact_corrections` table. Update `test_schema.py` to assert enums, triggers, and tables. | None | PLANNED |
| 2 | Migration Metadata & Runner Validation | Implement `schema_migrations` tracking table. Implement forward-only registry and runner `migrate(conn)` using SQLite `PRAGMA user_version`. Implement all runner validations: contiguous versions, out-of-bounds `user_version`, table exists but version is 0, idempotency, atomic transactions. Update `test_migration.py` to assert all validation rules, idempotency, and checksum verification. | Milestone 1 | PLANNED |

## Interface Contracts
### packages/database ↔ packages/domain
- `CaseRepository.save(case: Case, expected_revision: int, idempotency_key: str) -> Case`
- All CHECK constraints in schema must match enums in `packages/domain/value_objects.py` and `packages/domain/lifecycle.py` exactly.
- Enforce soft-deletion tombstone path via `is_deleted=1` on `cases`. Direct SQL deletion is blocked.
- Events and audits are append-only.

### Migration API
- `migrate(conn: sqlite3.Connection) -> List[Migration]`
  - Runs pending migrations.
  - Interacts directly with `sqlite3.Connection`. Does not use application Transaction Manager.
  - Idempotent: returns empty list if up-to-date.
  - Raises `MigrationError` on any validation failure or mid-apply failure.
