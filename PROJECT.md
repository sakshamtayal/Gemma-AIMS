# Project: SQLite Schema Correction and Verification

## Architecture
- **packages/database**: SQLite persistent storage layer implementing `CaseRepository` and peer repositories.
- **packages/domain**: Contains frozen domain models (`Case`, `UserGoal`, `Fact`, etc.), value objects, and lifecycle definitions.
- **Data Flow**: Domain aggregate mutations are persisted atomically via `CaseRepository.save()`.

## Milestones
| # | Name | Scope | Dependencies | Status |
|---|---|---|-------------|--------|
| 1 | Enum & Child Schema Alignment | Align SQLite schema enums with domain enums (R1) and add `user_goals` table (R2). | None | PLANNED |
| 2 | Operations & Triggers | Implement `operations` table (R3), case delete-blocking trigger (R4), and event/audit append-only triggers (R5). | Milestone 1 | PLANNED |
| 3 | Fact Lineage & Test Pass | Replace `superseded_by_id` with `fact_corrections` table (R6), align tests, and pass full schema suite. | Milestone 2 | PLANNED |

## Interface Contracts
### packages/database ↔ packages/domain
- `CaseRepository.save(case: Case, expected_revision: int, idempotency_key: str) -> Case`
- Domain objects (`Case`, `UserGoal`, etc.) are converted to/from SQLite tables.

## Code Layout
- `packages/database/schema.py`: Contains the SQL schema string `SCHEMA_SQL` and triggers.
- `packages/database/tests/test_schema.py`: Verifies the schema, constraints, indexes, and triggers.
