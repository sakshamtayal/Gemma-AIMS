# Milestone 2 Analysis: Operations & Triggers

This analysis defines the schema additions, table renames, triggers, and test updates for **Milestone 2: Operations & Triggers** in the NyayaBot database layer.

---

## Core Findings Summary
Milestone 2 introduces strict idempotency tracking via a new `operations` table, blocks direct SQL deletions of case roots using a `BEFORE DELETE` trigger on `cases`, renames `domain_events` to `case_events` while adding a `payload_digest` column, and protects `case_events` and `audit_events` from mutability via `BEFORE UPDATE` and `BEFORE DELETE` triggers.

---

## Detailed Analysis

### 1. Operations Table Design (Idempotency)
To support the exactly-once aggregate commit contract (see `docs/DATABASE_IMPLEMENTATION_PLAN.md:66-78`), the `operations` table must track executed commands.

#### Columns and Types
*   `case_id` (TEXT, NOT NULL): The identifier of the case within whose scope the operation is processed.
*   `idempotency_key` (TEXT, NOT NULL): The client-provided idempotency key.
*   `command_type` (TEXT, NOT NULL): The domain command class or name (e.g., `CreateCase`, `AddFact`).
*   `request_digest` (TEXT, NOT NULL): Integrity hash of the incoming request payload to prevent key reuse with different parameters.
*   `status` (TEXT, NOT NULL): The execution state of the operation, validated by a CHECK constraint.
*   `result_revision` (INTEGER, NULL): The case revision resulting from this command. Null if the command failed or is pending.
*   `result_reference` (TEXT, NULL): Optional reference to operation results or generated resources (e.g., an export/blob handle).
*   `created_at` (TEXT, NOT NULL): Timestamp when the operation was first registered.
*   `updated_at` (TEXT, NOT NULL): Timestamp of the last status update.

#### Constraints
*   `PRIMARY KEY (case_id, idempotency_key)`: Restricts idempotency key uniqueness to the scope of a single case.
*   `FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE RESTRICT`: Ensures operations cannot be orphaned and blocks deletion of the parent case.
*   `CHECK (status IN ('pending', 'completed', 'failed'))`: Enforces valid state transitions.

#### Indexes
*   `idx_operations_case ON operations(case_id)`: Speeds up lookup of all operations associated with a specific case.
*   Note: A unique composite index on `(case_id, idempotency_key)` is automatically created by SQLite to support the `PRIMARY KEY` constraint.

#### DDL Proposal
```sql
-- ---------------------------------------------------------------------------
-- 15. OPERATIONS — idempotency tracking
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

---

### 2. Case Deletion Blocking Trigger
To prevent accidental or malicious SQL deletions of cases (even those without child rows, which bypassed the `ON DELETE RESTRICT` foreign key constraint in Milestone 1), a `BEFORE DELETE` trigger must be installed on `cases`.

#### Trigger Proposal
```sql
CREATE TRIGGER block_cases_delete
BEFORE DELETE ON cases
FOR EACH ROW
BEGIN
    SELECT RAISE(ABORT, 'Direct SQL deletion of cases is blocked. Use soft delete is_deleted=1 instead.');
END;
```
*   **Behavior**: Any SQL `DELETE FROM cases ...` statement will raise a `sqlite3.IntegrityError` with the provided abort message, preserving the row and all children.

---

### 3. Renaming `domain_events` to `case_events` & Adding `payload_digest`
As mandated by rule **R5**, the `domain_events` table is renamed to `case_events`. A `payload_digest` column is added to record the cryptographic hash of the event's payload.

#### DDL Proposal
```sql
-- ---------------------------------------------------------------------------
-- 6. CASE EVENTS — append-only, versioned, redactable
-- ---------------------------------------------------------------------------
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

CREATE INDEX idx_events_case ON case_events(case_id, revision);
CREATE INDEX idx_events_type ON case_events(case_id, event_type);
```

---

### 4. Append-Only Invariants on Events
To guarantee historical integrity, both `case_events` and `audit_events` must block all updates and deletions using SQLite triggers.

#### Trigger Proposals
```sql
-- Triggers for case_events
CREATE TRIGGER block_case_events_update
BEFORE UPDATE ON case_events
FOR EACH ROW
BEGIN
    SELECT RAISE(ABORT, 'Updates are not allowed on append-only case_events table.');
END;

CREATE TRIGGER block_case_events_delete
BEFORE DELETE ON case_events
FOR EACH ROW
BEGIN
    SELECT RAISE(ABORT, 'Deletions are not allowed on append-only case_events table.');
END;

-- Triggers for audit_events
CREATE TRIGGER block_audit_events_update
BEFORE UPDATE ON audit_events
FOR EACH ROW
BEGIN
    SELECT RAISE(ABORT, 'Updates are not allowed on append-only audit_events table.');
END;

CREATE TRIGGER block_audit_events_delete
BEFORE DELETE ON audit_events
FOR EACH ROW
BEGIN
    SELECT RAISE(ABORT, 'Deletions are not allowed on append-only audit_events table.');
END;
```

---

### 5. Propose Test Updates in `test_schema.py`

To verify all implementations, the following modifications to `packages/database/tests/test_schema.py` are proposed:

#### A. Table List and Index Updates
1.  Update `TestTableExistence.ALL_TABLES` to replace `"domain_events"` with `"case_events"`, and add `"operations"`.
2.  Update `TestIndexes.REQUIRED_INDEXES` to add `"idx_operations_case"`.

#### B. Replace Case Deletion Test
The existing `test_delete_case_allowed_when_no_children` test must be replaced because the `BEFORE DELETE` trigger on `cases` blocks all deletions unconditionally.
```python
    def test_delete_case_blocked_when_no_children(self):
        """BEFORE DELETE trigger: deleting case is blocked even when there are no children."""
        with self.assertRaises((sqlite3.IntegrityError, sqlite3.OperationalError)) as ctx:
            self.conn.execute("DELETE FROM cases WHERE id='c1'")
        self.assertIn("Direct SQL deletion of cases is blocked", str(ctx.exception))
```

#### C. Add Operations Table Verifications
Add a new test class `TestOperationsTable` to verify column existence, status CHECK constraints, foreign key restrictions, and the composite primary key.
```python
class TestOperationsTable(unittest.TestCase):
    """Milestone 2: Operations table — columns, CHECK, keys."""

    def setUp(self):
        self.conn = _fresh_conn()
        self.conn.execute(
            "INSERT INTO cases (id, owner, jurisdiction, language, "
            "retention_state, state, created_at, updated_at) "
            "VALUES ('c1', 'user', 'IN-DL', 'en', 'standard_3yr', "
            "'Open', '2026-07-15', '2026-07-15')"
        )

    def tearDown(self):
        self.conn.close()

    def test_operations_table_has_all_columns(self):
        cursor = self.conn.execute("PRAGMA table_info(operations)")
        columns = {row[1] for row in cursor.fetchall()}
        expected = {"case_id", "idempotency_key", "command_type", "request_digest",
                    "status", "result_revision", "result_reference", "created_at", "updated_at"}
        self.assertEqual(columns, expected)

    def test_operations_rejects_invalid_status(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO operations (case_id, idempotency_key, command_type, "
                "request_digest, status, created_at, updated_at) "
                "VALUES ('c1', 'op-1', 'CreateCase', 'sha256:abc', 'invalid_status', "
                "'2026-07-15', '2026-07-15')"
            )

    def test_operations_accepts_valid_statuses(self):
        for status in ['pending', 'completed', 'failed']:
            with self.subTest(status=status):
                self.conn.execute(
                    "INSERT INTO operations (case_id, idempotency_key, command_type, "
                    "request_digest, status, created_at, updated_at) "
                    "VALUES ('c1', ?, 'CreateCase', 'sha256:abc', ?, "
                    "'2026-07-15', '2026-07-15')",
                    (f"op-{status}", status)
                )

    def test_operations_requires_valid_case(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO operations (case_id, idempotency_key, command_type, "
                "request_digest, status, created_at, updated_at) "
                "VALUES ('nonexistent', 'op-1', 'CreateCase', 'sha256:abc', 'pending', "
                "'2026-07-15', '2026-07-15')"
            )

    def test_operations_enforces_composite_primary_key(self):
        self.conn.execute(
            "INSERT INTO operations (case_id, idempotency_key, command_type, "
            "request_digest, status, created_at, updated_at) "
            "VALUES ('c1', 'op-1', 'CreateCase', 'sha256:abc', 'pending', "
            "'2026-07-15', '2026-07-15')"
        )
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO operations (case_id, idempotency_key, command_type, "
                "request_digest, status, created_at, updated_at) "
                "VALUES ('c1', 'op-1', 'OtherCommand', 'sha256:def', 'completed', "
                "'2026-07-15', '2026-07-15')"
            )
```

#### D. Rename and Update Case Events Verifications
Rename `TestDomainEventsTable` to `TestCaseEventsTable`, update table references, assert that `payload_digest` is present, and verify trigger blocks on `UPDATE` and `DELETE`.
```python
class TestCaseEventsTable(unittest.TestCase):
    """Milestone 2: Case events — append-only, JSON payload, schema version, digest."""

    def setUp(self):
        self.conn = _fresh_conn()
        self.conn.execute(
            "INSERT INTO cases (id, owner, jurisdiction, language, "
            "retention_state, state, created_at, updated_at) "
            "VALUES ('c1', 'user', 'IN-DL', 'en', 'standard_3yr', "
            "'Open', '2026-07-15', '2026-07-15')"
        )

    def tearDown(self):
        self.conn.close()

    def test_case_events_accepts_valid_json_payload(self):
        self.conn.execute(
            "INSERT INTO case_events (event_id, case_id, revision, "
            "correlation_id, timestamp, schema_version, event_type, payload, payload_digest) "
            "VALUES ('ev1', 'c1', 1, 'corr', '2026-07-15T00:00:00Z', '1.0.0', "
            "'CaseCreated', '{}', 'sha256:abc')"
        )

    def test_case_events_rejects_invalid_json_payload(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO case_events (event_id, case_id, revision, "
                "correlation_id, timestamp, schema_version, event_type, payload, payload_digest) "
                "VALUES ('ev1', 'c1', 1, 'corr', '2026-07-15T00:00:00Z', '1.0.0', "
                "'CaseCreated', 'not-json', 'sha256:abc')"
            )

    def test_case_events_append_only_blocks_update(self):
        self.conn.execute(
            "INSERT INTO case_events (event_id, case_id, revision, "
            "correlation_id, timestamp, schema_version, event_type, payload, payload_digest) "
            "VALUES ('ev1', 'c1', 1, 'corr', '2026-07-15T00:00:00Z', '1.0.0', "
            "'CaseCreated', '{}', 'sha256:abc')"
        )
        with self.assertRaises((sqlite3.IntegrityError, sqlite3.OperationalError)) as ctx:
            self.conn.execute("UPDATE case_events SET schema_version = '2.0.0' WHERE event_id = 'ev1'")
        self.assertIn("Updates are not allowed on append-only case_events table", str(ctx.exception))

    def test_case_events_append_only_blocks_delete(self):
        self.conn.execute(
            "INSERT INTO case_events (event_id, case_id, revision, "
            "correlation_id, timestamp, schema_version, event_type, payload, payload_digest) "
            "VALUES ('ev1', 'c1', 1, 'corr', '2026-07-15T00:00:00Z', '1.0.0', "
            "'CaseCreated', '{}', 'sha256:abc')"
        )
        with self.assertRaises((sqlite3.IntegrityError, sqlite3.OperationalError)) as ctx:
            self.conn.execute("DELETE FROM case_events WHERE event_id = 'ev1'")
        self.assertIn("Deletions are not allowed on append-only case_events table", str(ctx.exception))
```

#### E. Add Audit Events Append-Only Verifications
Add a test class `TestAuditEventsAppendOnly` to verify that `audit_events` blocks both `UPDATE` and `DELETE` queries.
```python
class TestAuditEventsAppendOnly(unittest.TestCase):
    """Milestone 2: Audit events append-only triggers."""

    def setUp(self):
        self.conn = _fresh_conn()
        self.conn.execute(
            "INSERT INTO cases (id, owner, jurisdiction, language, "
            "retention_state, state, created_at, updated_at) "
            "VALUES ('c1', 'user', 'IN-DL', 'en', 'standard_3yr', "
            "'Open', '2026-07-15', '2026-07-15')"
        )
        self.conn.execute(
            "INSERT INTO audit_events (id, case_id, action, actor, "
            "component_versions, policy_result, correlation_id, timestamp) "
            "VALUES ('a1', 'c1', 'create', 'user', '{}', 'ok', 'corr', '2026-07-15')"
        )

    def tearDown(self):
        self.conn.close()

    def test_audit_events_append_only_blocks_update(self):
        with self.assertRaises((sqlite3.IntegrityError, sqlite3.OperationalError)) as ctx:
            self.conn.execute("UPDATE audit_events SET actor = 'malicious' WHERE id = 'a1'")
        self.assertIn("Updates are not allowed on append-only audit_events table", str(ctx.exception))

    def test_audit_events_append_only_blocks_delete(self):
        with self.assertRaises((sqlite3.IntegrityError, sqlite3.OperationalError)) as ctx:
            self.conn.execute("DELETE FROM audit_events WHERE id = 'a1'")
        self.assertIn("Deletions are not allowed on append-only audit_events table", str(ctx.exception))
```
