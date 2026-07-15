# Handoff Report: Milestone 2 — Operations & Triggers

This report provides the read-only analysis and design specifications for implementing the operations table and triggers required for Milestone 2.

## 1. Observation

### A. Current Schema and Plans
*   **Database Implementation Plan**: In `docs/DATABASE_IMPLEMENTATION_PLAN.md` lines 100-102:
    > `100: | case_events | event ID unique, Case ID, Case revision, event type, schema version, timestamp, correlation ID, encrypted canonical payload, payload digest | immutable domain history, not replay source of truth |`
    > `101: | audit_events | audit ID unique, Case ID, action, actor reference, redacted policy result, version bundle, correlation ID, timestamp | redacted append-only execution ledger |`
    > `102: | operations | idempotency key unique in Case scope, command type, request digest, status, result revision, result reference, timestamps | exactly-once observable command behavior under retries |`
*   **Existing Domain Events Table**: In `packages/database/schema.py` lines 142-153:
    ```sql
    CREATE TABLE domain_events (
        event_id          TEXT PRIMARY KEY,
        case_id           TEXT NOT NULL,
        revision          INTEGER NOT NULL,
        correlation_id    TEXT NOT NULL,
        timestamp         TEXT NOT NULL,
        schema_version    TEXT NOT NULL,
        event_type        TEXT NOT NULL,
        payload           TEXT NOT NULL
                          CHECK (json_valid(payload)),
        FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE RESTRICT
    );
    ```
*   **Existing Deletion Bypass Test**: In `packages/database/tests/test_schema.py` lines 389-394:
    ```python
    def test_delete_case_allowed_when_no_children(self):
        """A case with zero child rows CAN be deleted (edge case for tests)."""
        self.conn.execute("DELETE FROM cases WHERE id='c1'")
        row = self.conn.execute("SELECT id FROM cases WHERE id='c1'").fetchone()
        self.assertIsNone(row)
    ```

### B. Trigger Mechanics (Verified)
*   Executing Python command `python -c "import sqlite3; conn = sqlite3.connect(':memory:'); conn.execute('CREATE TABLE t (id INT)'); conn.execute('CREATE TRIGGER tr BEFORE DELETE ON t BEGIN SELECT RAISE(ABORT, \'blocked\'); END;'); conn.execute('INSERT INTO t VALUES (1)'); conn.execute('DELETE FROM t')"` resulted in:
    > `sqlite3.IntegrityError: blocked`

---

## 2. Logic Chain

1.  **Idempotency and Operations (`operations` Table)**:
    *   *Requirement*: Track idempotency keys uniquely within each case scope.
    *   *Inference*: The table must use a composite primary key `PRIMARY KEY (case_id, idempotency_key)` to enforce uniqueness per case (Observation A).
    *   *Constraint*: To ensure referential integrity and block deletions of referenced case records, we add a foreign key: `FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE RESTRICT`.
    *   *Index*: Querying operations by case ID requires an index `idx_operations_case ON operations(case_id)`.

2.  **Strict Cases Deletion Prevention**:
    *   *Observation*: Currently, childless cases can be deleted via SQL commands since the foreign key restrictions (`ON DELETE RESTRICT`) do not apply to them (Observation A).
    *   *Inference*: A database-level `BEFORE DELETE ON cases` trigger is required to unconditionally block direct SQL deletes using SQLite's `RAISE(ABORT, '...')` mechanism.
    *   *Error Propagation*: This trigger will raise `sqlite3.IntegrityError` (Observation B), which must be handled and tested.

3.  **Renaming and Appending `payload_digest`**:
    *   *Requirement*: Rename `domain_events` to `case_events` (R5) and add `payload_digest` column.
    *   *Inference*: The new column `payload_digest` must be typed as `TEXT NOT NULL` and the table must be renamed, updating all associated indexes and test files.

4.  **Append-only Enforcements**:
    *   *Requirement*: Block updates and deletions on both `case_events` and `audit_events`.
    *   *Inference*: We must define two triggers (`BEFORE UPDATE` and `BEFORE DELETE`) for both `case_events` and `audit_events`. In SQLite, they cannot be combined into a single trigger using `OR` (Observation B). Thus, four separate triggers are needed.

5.  **Test Alignment**:
    *   *Observation*: The test `test_delete_case_allowed_when_no_children` is invalidated by the new trigger and must be modified.
    *   *Inference*: New test classes `TestOperationsTable` and `TestAuditEventsAppendOnly` must be added, and `TestDomainEventsTable` must be updated to `TestCaseEventsTable` to verify the columns, constraints, and triggers.

---

## 3. Caveats

*   **Subsecond Precision Timestamps**: SQLite lacks native date/time types; it stores timestamps as text. We assume the application layer formats timestamps uniformly (e.g. ISO 8601 UTC strings).
*   **Trigger Overrides**: These triggers will run unconditionally. If a database maintenance script ever needs to perform a physical purge of events or audit logs, these triggers must be dropped first or bypassed via special schema updates, which is the desired secure behavior for auditability.

---

## 4. Conclusion

The schema changes for Milestone 2 are cleanly mapped to specific, standard DDL tables and SQLite triggers that guarantee data integrity, idempotency, and audit trail append-only invariants. All proposed modifications to `schema.py` and `test_schema.py` are outlined in detail in `analysis.md`.

---

## 5. Verification Method

To verify these changes once implemented:
1.  **Run Command**:
    ```bash
    python -m unittest packages/database/tests/test_schema.py
    ```
2.  **Validation Criteria**:
    *   All 38 existing tests and the new tests for `operations`, trigger blocks on cases, and event append-only restrictions must pass.
    *   Check that `sqlite3.IntegrityError` is raised with the correct message when `DELETE FROM cases`, `UPDATE/DELETE case_events`, or `UPDATE/DELETE audit_events` are executed.
3.  **File Review**: Check that `packages/database/schema.py` contains the `operations` table, the renamed `case_events` table, and five total new triggers.
