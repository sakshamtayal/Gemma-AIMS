# Analysis: Milestone 2 — Operations & Triggers

This analysis details the implementation design and verification strategy for the database changes required under Milestone 2 (Operations & Triggers) for the NyayaBot system. It covers the database schema (`packages/database/schema.py`) and schema test updates (`packages/database/tests/test_schema.py`).

---

## 1. Idempotency Support: The `operations` Table

To meet the requirements of **R3 (Idempotency and Operations Table)**, we propose adding the `operations` table to the SQLite schema.

### Table Schema Structure
```sql
-- ---------------------------------------------------------------------------
-- 15. OPERATIONS — idempotency tracking for atomic commands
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
```

### Columns, Types, and Constraints Rationale
* **`case_id` (TEXT, NOT NULL)**: Links the operation to a specific Case aggregate. Enforces the boundary that operations are scoped per Case.
* **`idempotency_key` (TEXT, NOT NULL)**: The unique request identifier provided by the client/API layer.
* **`command_type` (TEXT, NOT NULL)**: Represents the action name (e.g., `CreateCase`, `ConfirmFact`, `AddEvidence`).
* **`request_digest` (TEXT, NOT NULL)**: Cryptographic hash (e.g., SHA-256) of the request payload to prevent payload tampering/mismatches under the same idempotency key.
* **`status` (TEXT, NOT NULL)**: Enum-like status tracking the execution phase. Guarded by:
  `CHECK (status IN ('pending', 'completed', 'failed'))`
* **`result_revision` (INTEGER, NULLABLE)**: The aggregate revision (`cases.revision`) resulting from a successful execution. Nullable for pending or failed operations.
* **`result_reference` (TEXT, NULLABLE)**: References to serialized command responses, returned resources, or error details (stored as text/JSON).
* **`created_at` / `updated_at` (TEXT, NOT NULL)**: Standard UTC ISO-8601 timestamps.
* **`PRIMARY KEY (case_id, idempotency_key)`**: Enforces the constraint that the idempotency key must be unique *within the scope of a Case*. This is aligned with exactly-once observable command retry rules.
* **`FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE RESTRICT`**: Ensures integrity by preventing case reference orphans.

### Required Indexes
To optimize queries and maintain constraint safety:
1. **Implicit Unique Index**: The primary key `(case_id, idempotency_key)` automatically generates a unique compound index. This optimizes retrieval of a specific operation by case and key.
2. **Case Index**: An explicit index on `case_id` to speed up list operations:
   ```sql
   CREATE INDEX idx_operations_case ON operations(case_id);
   ```

---

## 2. Enforcing Case Deletion Invariant (Tombstone Architecture)

To meet the requirements of **R4 (Enforce Case Tombstone Deletion)**, we block direct SQL `DELETE` operations on `cases` using a `BEFORE DELETE` trigger. This forces all delete operations to use the soft-delete tombstone path (`is_deleted = 1`).

### SQL Trigger Definition
```sql
CREATE TRIGGER cases_prevent_delete
BEFORE DELETE ON cases
BEGIN
    SELECT RAISE(ABORT, 'Direct SQL deletion of cases is blocked. Use is_deleted=1 tombstone path.');
END;
```

* **Rationale**: This trigger intercepts any direct SQL delete statement (`DELETE FROM cases WHERE id = ?`) and aborts it with an explicit error message before foreign-key constraint violations are evaluated.
* **Exception**: Python's `sqlite3` driver translates `RAISE(ABORT, ...)` into a `sqlite3.IntegrityError`.

---

## 3. Renaming `domain_events` to `case_events` & Adding `payload_digest`

To align the schema with the vocabulary of `DATABASE_IMPLEMENTATION_PLAN.md` and support tamper-evidence (R5), the `domain_events` table is renamed to `case_events`, and a `payload_digest` column is introduced.

### Table Schema Structure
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
```

### Required Index Renaming
The original index definitions must reflect the table name change:
```sql
CREATE INDEX idx_case_events_case ON case_events(case_id, revision);
CREATE INDEX idx_case_events_type ON case_events(case_id, event_type);
```

* **`payload_digest` (TEXT, NOT NULL)**: Stores a cryptographic digest (e.g., SHA-256) of the canonical event payload to support audit verification and detect out-of-band tampering.

---

## 4. Append-Only Enforcements on Events and Audits

Under **R5 (Complete Event and Audit Trails)**, both `case_events` and `audit_events` must be immutable (no updates or deletes permitted). We implement this using SQLite triggers on both `BEFORE UPDATE` and `BEFORE DELETE`.

### SQL Trigger Definitions

#### For `case_events` Table
```sql
CREATE TRIGGER case_events_prevent_update
BEFORE UPDATE ON case_events
BEGIN
    SELECT RAISE(ABORT, 'Updates are not allowed on case_events.');
END;

CREATE TRIGGER case_events_prevent_delete
BEFORE DELETE ON case_events
BEGIN
    SELECT RAISE(ABORT, 'Deletions are not allowed on case_events.');
END;
```

#### For `audit_events` Table
```sql
CREATE TRIGGER audit_events_prevent_update
BEFORE UPDATE ON audit_events
BEGIN
    SELECT RAISE(ABORT, 'Updates are not allowed on audit_events.');
END;

CREATE TRIGGER audit_events_prevent_delete
BEFORE DELETE ON audit_events
BEGIN
    SELECT RAISE(ABORT, 'Deletions are not allowed on audit_events.');
END;
```

---

## 5. Proposed Test Updates in `packages/database/tests/test_schema.py`

To verify these database layer rules, the test file must be updated as follows:

### Step A: Update Table and Index Registries
Modify the registries in `TestTableExistence` and `TestIndexes`:

```python
class TestTableExistence(unittest.TestCase):
    """All 14 domain tables + schema_version must exist."""

    ALL_TABLES = {
        "schema_version",
        "cases", "facts", "evidence", "drafts", "delegation_grants",
        "case_events", "audit_events",  # Renamed domain_events -> case_events
        "legal_issues", "applicable_laws", "citations",
        "strategies", "timeline_events", "trust_reports",
        "user_goals", "operations",      # Added operations
    }
```

```python
class TestIndexes(unittest.TestCase):
    """All common query patterns are indexed."""

    REQUIRED_INDEXES = {
        "idx_cases_owner",
        "idx_cases_state",
        "idx_facts_case",
        "idx_facts_status",
        "idx_evidence_case",
        "idx_drafts_case",
        "idx_case_events_case",         # Renamed from idx_events_case
        "idx_case_events_type",         # Renamed from idx_events_type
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
        "idx_operations_case",          # Added for operations
    }
```

### Step B: Rename `TestDomainEventsTable` and Verify `payload_digest`
```python
class TestCaseEventsTable(unittest.TestCase):
    """Task 4: Case events — append-only, JSON payload, schema version, payload digest."""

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
            "'CaseCreated', '{}', 'sha256-digest-placeholder')"
        )

    def test_case_events_rejects_invalid_json_payload(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO case_events (event_id, case_id, revision, "
                "correlation_id, timestamp, schema_version, event_type, payload, payload_digest) "
                "VALUES ('ev1', 'c1', 1, 'corr', '2026-07-15T00:00:00Z', '1.0.0', "
                "'CaseCreated', 'not-json', 'sha256-digest-placeholder')"
            )
```

### Step C: Add `TestOperationsTable`
```python
class TestOperationsTable(unittest.TestCase):
    """Milestone 2: Operations table columns, CHECK constraints, and scoping."""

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
            "case_id", "idempotency_key", "command_type", "request_digest",
            "status", "result_revision", "result_reference", "created_at", "updated_at"
        }
        self.assertEqual(columns, expected)

    def test_operations_accepts_valid_statuses(self):
        for status in ['pending', 'completed', 'failed']:
            with self.subTest(status=status):
                self.conn.execute(
                    "INSERT INTO operations (case_id, idempotency_key, command_type, "
                    "request_digest, status, result_revision, result_reference, created_at, updated_at) "
                    "VALUES ('c1', ?, 'CreateCase', 'digest', ?, 1, '{}', '2026-07-15', '2026-07-15')",
                    (f"key-{status}", status)
                )

    def test_operations_rejects_invalid_status(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO operations (case_id, idempotency_key, command_type, "
                "request_digest, status, result_revision, result_reference, created_at, updated_at) "
                "VALUES ('c1', 'key-1', 'CreateCase', 'digest', 'invalid_status', 1, '{}', '2026-07-15', '2026-07-15')"
            )

    def test_operations_enforces_idempotency_key_uniqueness_per_case(self):
        self.conn.execute(
            "INSERT INTO operations (case_id, idempotency_key, command_type, "
            "request_digest, status, result_revision, result_reference, created_at, updated_at) "
            "VALUES ('c1', 'key-dup', 'CreateCase', 'digest', 'completed', 1, '{}', '2026-07-15', '2026-07-15')"
        )
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO operations (case_id, idempotency_key, command_type, "
                "request_digest, status, result_revision, result_reference, created_at, updated_at) "
                "VALUES ('c1', 'key-dup', 'CreateCase', 'digest-diff', 'completed', 1, '{}', '2026-07-15', '2026-07-15')"
            )

    def test_operations_allows_same_idempotency_key_on_different_cases(self):
        self.conn.execute(
            "INSERT INTO cases (id, owner, jurisdiction, language, "
            "retention_state, state, created_at, updated_at) "
            "VALUES ('c2', 'user', 'IN-DL', 'en', 'standard_3yr', "
            "'Open', '2026-07-15', '2026-07-15')"
        )
        self.conn.execute(
            "INSERT INTO operations (case_id, idempotency_key, command_type, "
            "request_digest, status, result_revision, result_reference, created_at, updated_at) "
            "VALUES ('c1', 'key-shared', 'CreateCase', 'digest', 'completed', 1, '{}', '2026-07-15', '2026-07-15')"
        )
        # Should not raise an error because key-shared is uniquely bound to c2 in the second insert.
        self.conn.execute(
            "INSERT INTO operations (case_id, idempotency_key, command_type, "
            "request_digest, status, result_revision, result_reference, created_at, updated_at) "
            "VALUES ('c2', 'key-shared', 'CreateCase', 'digest', 'completed', 1, '{}', '2026-07-15', '2026-07-15')"
        )
```

### Step D: Update Case Deletion Block Tests in `TestForeignKeyEnforcement`
Update/rename the test checking case deletion behavior. Deleting a childless case must now raise `sqlite3.IntegrityError` or `sqlite3.OperationalError` due to the `cases_prevent_delete` trigger.

```python
    def test_delete_case_blocked_by_trigger_even_with_no_children(self):
        """BEFORE DELETE trigger on cases: direct deletion is ALWAYS blocked."""
        with self.assertRaises((sqlite3.IntegrityError, sqlite3.OperationalError)):
            self.conn.execute("DELETE FROM cases WHERE id='c1'")
```

### Step E: Add `TestAppendOnlyTriggers`
```python
class TestAppendOnlyTriggers(unittest.TestCase):
    """Milestone 2: Test that case_events and audit_events are append-only."""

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
            "'CaseCreated', '{}', 'sha-256-placeholder')"
        )
        self.conn.execute(
            "INSERT INTO audit_events (id, case_id, action, actor, "
            "component_versions, policy_result, correlation_id, timestamp) "
            "VALUES ('au1', 'c1', 'create', 'user', '{}', 'ok', 'corr', '2026-07-15')"
        )

    def tearDown(self):
        self.conn.close()

    def test_case_events_blocks_update(self):
        with self.assertRaises((sqlite3.IntegrityError, sqlite3.OperationalError)):
            self.conn.execute("UPDATE case_events SET event_type='Modified' WHERE event_id='ev1'")

    def test_case_events_blocks_delete(self):
        with self.assertRaises((sqlite3.IntegrityError, sqlite3.OperationalError)):
            self.conn.execute("DELETE FROM case_events WHERE event_id='ev1'")

    def test_audit_events_blocks_update(self):
        with self.assertRaises((sqlite3.IntegrityError, sqlite3.OperationalError)):
            self.conn.execute("UPDATE audit_events SET action='hacked' WHERE id='au1'")

    def test_audit_events_blocks_delete(self):
        with self.assertRaises((sqlite3.IntegrityError, sqlite3.OperationalError)):
            self.conn.execute("DELETE FROM audit_events WHERE id='au1'")
```
