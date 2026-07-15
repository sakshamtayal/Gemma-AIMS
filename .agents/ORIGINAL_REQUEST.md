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
