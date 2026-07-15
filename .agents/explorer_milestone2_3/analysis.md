# Milestone 2: Operations & Triggers Analysis

This document provides a detailed read-only investigation and design analysis for the database schema updates required in Milestone 2: Operations & Triggers.

---

## 1. Idempotency Support: The `operations` Table

To prevent side effects on retryable commands, we introduce an `operations` table scoped per case.

### Columns, Types, and Constraints
The table maps to the properties specified in `docs/DATABASE_IMPLEMENTATION_PLAN.md` (idempotency key unique in Case scope, command type, request digest, status, result revision, result reference, timestamps).

| Column Name | SQLite Type | Constraints / Description |
|---|---|---|
| `case_id` | `TEXT` | `NOT NULL`, references `cases(id) ON DELETE RESTRICT`. |
| `idempotency_key` | `TEXT` | `NOT NULL`, unique within the scope of a Case. |
| `command_type` | `TEXT` | `NOT NULL`, e.g., `'CreateCase'`, `'AddFact'`, etc. |
| `request_digest` | `TEXT` | `NOT NULL`, a hash/digest of the input parameters to verify payload match. |
| `status` | `TEXT` | `NOT NULL`, with a check constraint: `CHECK (status IN ('pending', 'completed', 'failed'))`. |
| `result_revision` | `INTEGER` | `NULL` or the resulting case revision upon completion. |
| `result_reference` | `TEXT` | `NULL` or references the result payload or event details. |
| `created_at` | `TEXT` | `NOT NULL` timestamp. |
| `updated_at` | `TEXT` | `NOT NULL` timestamp. |

#### Composite Primary Key
We enforce "idempotency key unique in Case scope" by specifying:
```sql
PRIMARY KEY (case_id, idempotency_key)
```
This guarantees uniqueness of the idempotency key for any single case, while allowing different cases to use the same idempotency key.

### Required Indexes
1. **Implicit Unique Index**: Declaring `PRIMARY KEY (case_id, idempotency_key)` automatically creates a unique index on `(case_id, idempotency_key)` to enforce the constraint.
2. **Case Query Optimization Index**: To quickly lookup/filter operations associated with a specific case:
   ```sql
   CREATE INDEX idx_operations_case ON operations(case_id);
   ```

---

## 2. Deletion Block Trigger on `cases`

The design prevents direct SQL deletion of case records in the database, reserving deletion only to the domain aggregate tombstone path (updating `is_deleted = 1`).

### SQLite Trigger Implementation
We implement a `BEFORE DELETE` trigger on the `cases` table:

```sql
CREATE TRIGGER block_cases_delete
BEFORE DELETE ON cases
BEGIN
    SELECT RAISE(ABORT, 'Direct SQL deletion of cases is blocked. Use soft delete (is_deleted=1) instead.');
END;
```

### Behavior and Error Handling
When a direct `DELETE FROM cases WHERE id = ...` statement is executed, this trigger executes before any changes are applied:
- The `RAISE(ABORT, ...)` function immediately stops execution of the current SQL statement.
- The transaction remains active (but aborted at the statement level, or rolled back if not handled).
- A `sqlite3.IntegrityError` or `sqlite3.OperationalError` (specifically `IntegrityError` in standard Python SQLite workflows) is raised, carrying the error message specified in the trigger.

---

## 3. Renaming `domain_events` to `case_events` & Adding `payload_digest`

We rename the table `domain_events` to `case_events` for consistency with the domain model and add a `payload_digest` column to support tamper-evidence.

### Revised Table Definition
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
```

### Revised Index Definitions
We rename the corresponding indexes to align with the new table name:
```sql
CREATE INDEX idx_case_events_case ON case_events(case_id, revision);
CREATE INDEX idx_case_events_type ON case_events(case_id, event_type);
```

---

## 4. Append-Only Invariants on Events

To satisfy the R5 security and auditing guarantees, `case_events` and `audit_events` must be write-once/append-only. No updates or deletions are allowed via standard SQL.

### Triggers for `case_events`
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
```

### Triggers for `audit_events`
```sql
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

---

## 5. Proposed Test Updates in `test_schema.py`

### 5.1 Updates to `TestTableExistence.ALL_TABLES`
Replace `domain_events` with `case_events` and add `operations`.
```python
    ALL_TABLES = {
        "schema_version",
        "cases", "facts", "evidence", "drafts", "delegation_grants",
        "case_events", "audit_events", "operations",
        "legal_issues", "applicable_laws", "citations",
        "strategies", "timeline_events", "trust_reports",
        "user_goals",
    }
```

### 5.2 Updates to `TestIndexes.REQUIRED_INDEXES`
Replace `idx_events_case`/`idx_events_type` with `idx_case_events_case`/`idx_case_events_type`, and add `idx_operations_case`.
```python
    REQUIRED_INDEXES = {
        "idx_cases_owner",
        "idx_cases_state",
        "idx_facts_case",
        "idx_facts_status",
        "idx_evidence_case",
        "idx_drafts_case",
        "idx_case_events_case",
        "idx_case_events_type",
        "idx_audit_case",
        "idx_grants_delegatee",
        "idx_grants_case",
        "idx_legal_issues_case",
        "idx_applicable_laws_case",
        "idx_citations_case",
        "idx_strategies_case",
        "idx_timeline_events_case",
        "idx_trust_reports_case",
        "idx_user_goals_case",
        "idx_operations_case",
    }
```

### 5.3 Test Class for `operations` Table
```python
class TestOperationsTable(unittest.TestCase):
    """Test Operations table columns, types, and constraints."""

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
        expected = {
            "case_id", "idempotency_key", "command_type",
            "request_digest", "status", "result_revision",
            "result_reference", "created_at", "updated_at"
        }
        self.assertEqual(columns, expected)

    def test_operations_rejects_invalid_status(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO operations (case_id, idempotency_key, command_type, "
                "request_digest, status, created_at, updated_at) "
                "VALUES ('c1', 'key1', 'CreateCase', 'digest123', 'bad_status', "
                "'2026-07-15', '2026-07-15')"
            )

    def test_operations_enforces_idempotency_key_uniqueness_per_case(self):
        # Insert first operation
        self.conn.execute(
            "INSERT INTO operations (case_id, idempotency_key, command_type, "
            "request_digest, status, created_at, updated_at) "
            "VALUES ('c1', 'key1', 'CreateCase', 'digest123', 'completed', "
            "'2026-07-15', '2026-07-15')"
        )
        # Attempt to insert same idempotency key for the same case should fail
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO operations (case_id, idempotency_key, command_type, "
                "request_digest, status, created_at, updated_at) "
                "VALUES ('c1', 'key1', 'AddFact', 'digest456', 'completed', "
                "'2026-07-15', '2026-07-15')"
            )

    def test_operations_allows_same_key_for_different_cases(self):
        # Insert second case
        self.conn.execute(
            "INSERT INTO cases (id, owner, jurisdiction, language, "
            "retention_state, state, created_at, updated_at) "
            "VALUES ('c2', 'user', 'IN-DL', 'en', 'standard_3yr', "
            "'Open', '2026-07-15', '2026-07-15')"
        )
        self.conn.execute(
            "INSERT INTO operations (case_id, idempotency_key, command_type, "
            "request_digest, status, created_at, updated_at) "
            "VALUES ('c1', 'key1', 'CreateCase', 'digest123', 'completed', "
            "'2026-07-15', '2026-07-15')"
        )
        # Insert same key for case 'c2' should succeed
        self.conn.execute(
            "INSERT INTO operations (case_id, idempotency_key, command_type, "
            "request_digest, status, created_at, updated_at) "
            "VALUES ('c2', 'key1', 'CreateCase', 'digest123', 'completed', "
            "'2026-07-15', '2026-07-15')"
        )
        rows = self.conn.execute("SELECT case_id FROM operations WHERE idempotency_key='key1'").fetchall()
        self.assertEqual(len(rows), 2)
```

### 5.4 Update to Class `TestCaseEventsTable` (Renamed from `TestDomainEventsTable`)
```python
class TestCaseEventsTable(unittest.TestCase):
    """Task 4: Case events — append-only, JSON payload, schema version, digest."""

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

    def test_case_events_table_has_all_columns(self):
        cursor = self.conn.execute("PRAGMA table_info(case_events)")
        columns = {row[1] for row in cursor.fetchall()}
        expected = {"event_id", "case_id", "revision", "correlation_id",
                    "timestamp", "schema_version", "event_type", "payload",
                    "payload_digest"}
        self.assertEqual(columns, expected)

    def test_case_events_accepts_valid_json_payload(self):
        self.conn.execute(
            "INSERT INTO case_events (event_id, case_id, revision, "
            "correlation_id, timestamp, schema_version, event_type, payload, payload_digest) "
            "VALUES ('ev1', 'c1', 1, 'corr', '2026-07-15T00:00:00Z', '1.0.0', "
            "'CaseCreated', '{}', 'sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855')"
        )

    def test_case_events_rejects_invalid_json_payload(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO case_events (event_id, case_id, revision, "
                "correlation_id, timestamp, schema_version, event_type, payload, payload_digest) "
                "VALUES ('ev1', 'c1', 1, 'corr', '2026-07-15T00:00:00Z', '1.0.0', "
                "'CaseCreated', 'not-json', 'sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855')"
            )
```

### 5.5 Update to `TestForeignKeyEnforcement` for Case Deletion Trigger
Replace `test_delete_case_allowed_when_no_children` with:
```python
    def test_delete_case_blocked_unconditionally_by_trigger(self):
        """BEFORE DELETE trigger blocks deletion of any case, regardless of children."""
        with self.assertRaises((sqlite3.IntegrityError, sqlite3.OperationalError)) as ctx:
            self.conn.execute("DELETE FROM cases WHERE id='c1'")
        self.assertIn("Direct SQL deletion of cases is blocked", str(ctx.exception))
```

### 5.6 Test Class for Append-Only Enforcement
```python
class TestAppendOnlyTriggers(unittest.TestCase):
    """Verify that case_events and audit_events reject UPDATE and DELETE operations."""

    def setUp(self):
        self.conn = _fresh_conn()
        self.conn.execute(
            "INSERT INTO cases (id, owner, jurisdiction, language, "
            "retention_state, state, created_at, updated_at) "
            "VALUES ('c1', 'user', 'IN-DL', 'en', 'standard_3yr', "
            "'Open', '2026-07-15', '2026-07-15')"
        )
        self.conn.execute(
            "INSERT INTO case_events (event_id, case_id, revision, "
            "correlation_id, timestamp, schema_version, event_type, payload, payload_digest) "
            "VALUES ('ev1', 'c1', 1, 'corr', '2026-07-15T00:00:00Z', '1.0.0', "
            "'CaseCreated', '{}', 'sha256:digest')"
        )
        self.conn.execute(
            "INSERT INTO audit_events (id, case_id, action, actor, "
            "component_versions, policy_result, correlation_id, timestamp) "
            "VALUES ('a1', 'c1', 'create', 'user', '{}', 'ok', 'corr', '2026-07-15')"
        )

    def tearDown(self):
        self.conn.close()

    def test_case_events_block_update(self):
        with self.assertRaises((sqlite3.IntegrityError, sqlite3.OperationalError)) as ctx:
            self.conn.execute("UPDATE case_events SET event_type='Modified' WHERE event_id='ev1'")
        self.assertIn("Updates to case_events are not allowed", str(ctx.exception))

    def test_case_events_block_delete(self):
        with self.assertRaises((sqlite3.IntegrityError, sqlite3.OperationalError)) as ctx:
            self.conn.execute("DELETE FROM case_events WHERE event_id='ev1'")
        self.assertIn("Deletions from case_events are not allowed", str(ctx.exception))

    def test_audit_events_block_update(self):
        with self.assertRaises((sqlite3.IntegrityError, sqlite3.OperationalError)) as ctx:
            self.conn.execute("UPDATE audit_events SET action='Modified' WHERE id='a1'")
        self.assertIn("Updates to audit_events are not allowed", str(ctx.exception))

    def test_audit_events_block_delete(self):
        with self.assertRaises((sqlite3.IntegrityError, sqlite3.OperationalError)) as ctx:
            self.conn.execute("DELETE FROM audit_events WHERE id='a1'")
        self.assertIn("Deletions from audit_events are not allowed", str(ctx.exception))
```
