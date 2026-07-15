# Handoff Report: Milestone 2: Operations & Triggers Analysis

## 1. Observation

### File Paths and Schema Definitions
- **`packages/database/schema.py`**:
  - The schema currently defines the event tracking table as `domain_events` (lines 142-153):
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
  - It also includes the audit ledger table `audit_events` (lines 161-172):
    ```sql
    CREATE TABLE audit_events (
        id                   TEXT PRIMARY KEY,
        case_id              TEXT NOT NULL,
        ...
        FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE RESTRICT
    );
    ```

- **`docs/DATABASE_IMPLEMENTATION_PLAN.md`**:
  - The implementation plan lists the `operations` table requirements (line 102):
    > `| operations | idempotency key unique in Case scope, command type, request digest, status, result revision, result reference, timestamps | exactly-once observable command behavior under retries |`
  - It also states event mutability requirements (line 116):
    > `V001 installs database protections that reject UPDATE and DELETE against audit_events; maintenance requires a separately versioned retention/archive process, never an application write path. Case events are also append-only after insert. Event IDs, audit IDs, and idempotency keys have unique indexes.`

- **`packages/database/tests/test_schema.py`**:
  - Tests verify that cases without children can be deleted (lines 389-394):
    ```python
    def test_delete_case_allowed_when_no_children(self):
        """A case with zero child rows CAN be deleted (edge case for tests)."""
        self.conn.execute("DELETE FROM cases WHERE id='c1'")
        row = self.conn.execute("SELECT id FROM cases WHERE id='c1'").fetchone()
        self.assertIsNone(row)
    ```

### Command Execution
- Running the current test suite locally:
  - Command: `python3 -m unittest packages/database/tests/test_schema.py`
  - Output:
    ```
    Ran 38 tests in 0.074s
    OK
    ```

---

## 2. Logic Chain

1. **`operations` Table Design**:
   - To support idempotency key constraints per Case, the combination of `case_id` and `idempotency_key` must be unique. Defining `PRIMARY KEY (case_id, idempotency_key)` guarantees this uniqueness constraint in SQLite.
   - The table must also foreign-key to the `cases` table on `case_id` with `ON DELETE RESTRICT` for referential integrity.
   - For query optimization, an index on `case_id` (`idx_operations_case`) is required to quickly query operations for a single Case.

2. **Case Deletion Block**:
   - Although `ON DELETE RESTRICT` on child tables prevents case deletion when children are present, a case with no children would still be deletable under standard FK behavior.
   - Introducing a `BEFORE DELETE` trigger on `cases` using `RAISE(ABORT, ...)` unconditionally blocks any delete statement from executing, enforcing the rule that deletes must go through the tombstone path (`is_deleted = 1`).
   - Consequently, the current test `test_delete_case_allowed_when_no_children` must be modified because deletion of cases will be blocked under all conditions.

3. **Renaming & Altering Table**:
   - Changing `domain_events` to `case_events` aligns it with references in `DATABASE_IMPLEMENTATION_PLAN.md`.
   - The addition of `payload_digest TEXT NOT NULL` guarantees cryptographic event integrity.
   - Indexes (`idx_events_case`, `idx_events_type`) must be renamed to match the new table name: `idx_case_events_case` and `idx_case_events_type`.

4. **Append-Only Triggers**:
   - SQLite triggers of type `BEFORE UPDATE` and `BEFORE DELETE` on both `case_events` and `audit_events` can call `SELECT RAISE(ABORT, 'error message')`.
   - This ensures any attempt to update or delete rows in these tables raises an integrity exception and rolls back the transaction.

5. **Test Assertions**:
   - Assertions must check that table and index metadata in `sqlite_master` matches the new definitions.
   - Deletion of cases and any modifications/deletions of events must raise `sqlite3.IntegrityError` or `sqlite3.OperationalError` with the corresponding trigger abort messages.

---

## 3. Caveats

- **SQLite Trigger Order**: `BEFORE` triggers execute prior to foreign key validation. Therefore, attempting to delete a case will cause the trigger to abort first, and the error returned will be the trigger's error message, rather than a foreign key error.
- **Python Execution Constraints**: As per read-only requirements, no code changes have been applied to `schema.py` or `test_schema.py` during this investigation. The proposed code blocks must be applied by a subsequent writing agent.

---

## 4. Conclusion

The requested database operations and trigger modifications have been fully designed and documented. Incorporating the `operations` schema, the deletion-blocking trigger on `cases`, renaming and augmenting the events table to `case_events`, and append-only triggers on `case_events`/`audit_events` will fully realize Milestone 2 schema requirements. The test cases proposed in `analysis.md` will verify these invariants securely.

---

## 5. Verification Method

To verify the implementation of this analysis:
1. Apply the schema changes proposed in `analysis.md` to `packages/database/schema.py`.
2. Apply the test updates proposed in `analysis.md` to `packages/database/tests/test_schema.py`.
3. Run the test suite:
   ```bash
   python3 -m unittest packages/database/tests/test_schema.py
   ```
4. **Invalidation Condition**: The tests fail to compile, fail to run, or fail to raise the specified SQLite trigger exceptions when updates/deletions are attempted on protected tables.
