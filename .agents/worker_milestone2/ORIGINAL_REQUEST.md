## 2026-07-15T04:05:17Z
You are the Worker subagent for Milestone 2: Operations & Triggers.
Your goal is to implement the schema and test corrections required for Milestone 2:
1. Modify `packages/database/schema.py`:
   - Add the `operations` table:
     ```sql
     -- ---------------------------------------------------------------------------
     -- 15. OPERATIONS — idempotency key tracking
     -- ---------------------------------------------------------------------------
     CREATE TABLE operations (
         case_id           TEXT NOT NULL,
         idempotency_key   TEXT NOT NULL,
         command_type      TEXT NOT NULL,
         request_digest    TEXT NOT NULL,
         status            TEXT NOT NULL
                           CHECK (status IN ('pending', 'completed', 'failed')),
         result_revision   INTEGER,
         result_reference  TEXT,
         created_at        TEXT NOT NULL,
         updated_at        TEXT NOT NULL,
         PRIMARY KEY (case_id, idempotency_key),
         FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE RESTRICT
     );

     CREATE INDEX idx_operations_case ON operations(case_id);
     ```
   - Block direct case deletes on `cases`:
     ```sql
     CREATE TRIGGER block_cases_delete
     BEFORE DELETE ON cases
     BEGIN
         SELECT RAISE(ABORT, 'Direct SQL deletion of cases is blocked. Use soft delete (is_deleted=1) instead.');
     END;
     ```
   - Rename the `domain_events` table to `case_events` (R5) and add `payload_digest` TEXT NOT NULL column. Rename its indexes:
     ```sql
     CREATE TABLE case_events (
         event_id          TEXT PRIMARY KEY,
         case_id           TEXT NOT NULL,
         revision          INTEGER NOT NULL,
         correlation_id    TEXT NOT NULL,
         timestamp         TEXT NOT NULL,
         schema_version    TEXT NOT NULL,
         event_type        TEXT NOT NULL,
         payload           TEXT NOT NULL
                           CHECK (json_valid(payload)),
         payload_digest    TEXT NOT NULL,
         FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE RESTRICT
     );

     CREATE INDEX idx_case_events_case ON case_events(case_id, revision);
     CREATE INDEX idx_case_events_type ON case_events(case_id, event_type);
     ```
   - Add append-only triggers on `case_events` and `audit_events`:
     ```sql
     CREATE TRIGGER block_case_events_update
     BEFORE UPDATE ON case_events
     BEGIN
         SELECT RAISE(ABORT, 'Updates to case_events are not allowed (append-only).');
     END;

     CREATE TRIGGER block_case_events_delete
     BEFORE DELETE ON case_events
     BEGIN
         SELECT RAISE(ABORT, 'Deletions from case_events are not allowed (append-only).');
     END;

     CREATE TRIGGER block_audit_events_update
     BEFORE UPDATE ON audit_events
     BEGIN
         SELECT RAISE(ABORT, 'Updates to audit_events are not allowed (append-only).');
     END;

     CREATE TRIGGER block_audit_events_delete
     BEFORE DELETE ON audit_events
     BEGIN
         SELECT RAISE(ABORT, 'Deletions from audit_events are not allowed (append-only).');
     END;
     ```
2. Modify `packages/database/tests/test_schema.py`:
   - Replace `"domain_events"` with `"case_events"` and add `"operations"` in `TestTableExistence.ALL_TABLES`.
   - Update `TestIndexes.REQUIRED_INDEXES`: replace `idx_events_case` and `idx_events_type` with `idx_case_events_case` and `idx_case_events_type`, and add `idx_operations_case`.
   - In `TestForeignKeyEnforcement`, replace `test_delete_case_allowed_when_no_children` with:
     ```python
     def test_delete_case_blocked_unconditionally_by_trigger(self):
         """BEFORE DELETE trigger blocks deletion of any case, regardless of children."""
         with self.assertRaises((sqlite3.IntegrityError, sqlite3.OperationalError)) as ctx:
             self.conn.execute("DELETE FROM cases WHERE id='c1'")
         self.assertIn("Direct SQL deletion of cases is blocked", str(ctx.exception))
     ```
   - Rename test class `TestDomainEventsTable` to `TestCaseEventsTable` and update to check table `"case_events"`, columns including `payload_digest`, and test insertions.
   - Add the `TestOperationsTable` test class to verify `operations` columns, status validation, and case idempotency-key uniqueness per case.
   - Add the `TestAppendOnlyTriggers` test class to verify that `case_events` and `audit_events` updates and deletes raise abort exceptions.
3. Run the unit tests via terminal command `python -m unittest packages.database.tests.test_schema -v` and verify they pass.
4. Write your work summary, command run output, and status in `handoff.md` in your working directory: /home/lakshay/Desktop/projects/gemma/.agents/worker_milestone2/
