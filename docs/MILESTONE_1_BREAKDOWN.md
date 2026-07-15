# MILESTONE 1: packages/database — Task Breakdown

**Generated:** 2026-07-15
**Milestone Goal:** Build the persistence layer that faithfully stores and retrieves the frozen `packages/domain` model. No business logic.
**Workflow:** Gemini Flash breaks down → DeepSeek V4 Pro reviews → Hermes implements one task at a time.

---

## TASK 1: Repository Interfaces

**Files:**
- `packages/database/interfaces.py` (new)
- `packages/database/__init__.py` (new, partial — exports interfaces only)
- `packages/database/pyproject.toml` (new)

**Dependencies:** `packages/domain` (frozen)

**What to build:**
Define Python `Protocol` classes (PEP 544) that specify the persistence contract. No implementations — just signatures. These allow mocking for tests before any SQLite code exists.

```python
from typing import Protocol, Optional, List
from packages.domain import (
    Case, Fact, Evidence, Draft, TrustReport, TimelineEvent,
    AuditEvent, DelegationGrant, CaseEvent, CaseState
)

class CaseRepository(Protocol):
    def get(self, case_id: str) -> Optional[Case]: ...
    def save(self, case: Case, expected_revision: int) -> Case: ...
    def delete(self, case_id: str) -> None: ...

class FactRepository(Protocol):
    def list_by_case(self, case_id: str) -> List[Fact]: ...
    def get(self, case_id: str, fact_id: str) -> Optional[Fact]: ...

class EvidenceRepository(Protocol):
    def list_by_case(self, case_id: str) -> List[Evidence]: ...
    def get(self, case_id: str, evidence_id: str) -> Optional[Evidence]: ...

class DraftRepository(Protocol):
    def list_by_case(self, case_id: str) -> List[Draft]: ...
    def get(self, case_id: str, draft_id: str) -> Optional[Draft]: ...

class EventRepository(Protocol):
    def append(self, case_id: str, event: CaseEvent) -> None: ...
    def list_by_case(self, case_id: str) -> List[CaseEvent]: ...
    def list_raw_by_case(self, case_id: str) -> List[CaseEvent]: ...

class DelegationGrantRepository(Protocol):
    def list_by_case(self, case_id: str) -> List[DelegationGrant]: ...
    def get(self, case_id: str, grant_id: str) -> Optional[DelegationGrant]: ...

class AuditEventRepository(Protocol):
    def append(self, case_id: str, event: AuditEvent) -> None: ...
    def list_by_case(self, case_id: str) -> List[AuditEvent]: ...

class TimelineRepository(Protocol):
    def list_by_case(self, case_id: str) -> List[TimelineEvent]: ...

class TrustReportRepository(Protocol):
    def list_by_case(self, case_id: str) -> List[TrustReport]: ...
```

**Definition of Done:**
- [ ] All Protocol classes defined with exact domain entity return types
- [ ] No imports outside `packages/domain` and stdlib `typing`
- [ ] `packages/database/pyproject.toml` declares `packages.domain` as only dependency
- [ ] `pip install --no-build-isolation --no-deps ./packages/database` succeeds (no source yet, just metadata)
- [ ] Import boundary test passes (no AI/RAG/ShieldAI/UI imports)

---

## TASK 2: SQLite Schema

**Files:**
- `packages/database/schema.py` (new)
- `packages/database/sql/v001_initial.sql` (new)

**Dependencies:** Task 1

**What to build:**
The exact SQLite schema that persists every domain entity. Derived from `docs/DATABASE.md` and the frozen domain entities.

### Table: `cases`
```sql
CREATE TABLE cases (
    id              TEXT PRIMARY KEY,
    owner           TEXT NOT NULL,
    jurisdiction    TEXT NOT NULL,         -- Jurisdiction enum value
    language        TEXT NOT NULL,
    retention_state TEXT NOT NULL,         -- RetentionState enum value
    state           TEXT NOT NULL,         -- CaseState enum value
    revision        INTEGER NOT NULL DEFAULT 1,
    created_at      TEXT NOT NULL,         -- ISO 8601 UTC
    updated_at      TEXT NOT NULL,
    is_deleted      INTEGER NOT NULL DEFAULT 0  -- tombstone flag
);
CREATE INDEX idx_cases_owner ON cases(owner);
CREATE INDEX idx_cases_state ON cases(state);
```

### Table: `facts`
```sql
CREATE TABLE facts (
    id              TEXT NOT NULL,
    case_id         TEXT NOT NULL,
    value           TEXT NOT NULL,
    sensitivity     TEXT NOT NULL,         -- Sensitivity enum value
    provenance      TEXT NOT NULL,         -- JSON: {source_type, source_id, timestamp}
    status          TEXT NOT NULL,         -- FactStatus enum value
    confidence      REAL NOT NULL,
    created_at      TEXT NOT NULL,
    PRIMARY KEY (case_id, id),
    FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE CASCADE
);
CREATE INDEX idx_facts_case ON facts(case_id);
CREATE INDEX idx_facts_status ON facts(case_id, status);
```

### Table: `evidence`
```sql
CREATE TABLE evidence (
    id              TEXT NOT NULL,
    case_id         TEXT NOT NULL,
    integrity_hash  TEXT NOT NULL,
    origin          TEXT NOT NULL,
    access_scope    TEXT NOT NULL,         -- AccessScope enum value
    parser_state    TEXT NOT NULL,         -- EvidenceParserState enum value
    certification   TEXT,                  -- JSON or NULL (EvidenceCertification removed)
    created_at      TEXT NOT NULL,
    PRIMARY KEY (case_id, id),
    FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE CASCADE
);
CREATE INDEX idx_evidence_case ON evidence(case_id);
```

### Table: `drafts`
```sql
CREATE TABLE drafts (
    id                 TEXT NOT NULL,
    case_id            TEXT NOT NULL,
    template_version   TEXT NOT NULL,
    verification_state TEXT NOT NULL,      -- VerificationState enum value
    approval_state     TEXT NOT NULL,      -- ApprovalState enum value
    fact_bindings      TEXT NOT NULL,      -- JSON (recursively frozen mapping)
    placeholders       TEXT NOT NULL,      -- JSON array of strings
    created_at         TEXT NOT NULL,
    PRIMARY KEY (case_id, id),
    FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE CASCADE
);
CREATE INDEX idx_drafts_case ON drafts(case_id);
```

### Table: `domain_events` (append-only)
```sql
CREATE TABLE domain_events (
    event_id         TEXT PRIMARY KEY,
    case_id          TEXT NOT NULL,
    revision         INTEGER NOT NULL,
    correlation_id   TEXT NOT NULL,
    timestamp        TEXT NOT NULL,
    schema_version   TEXT NOT NULL,
    event_type       TEXT NOT NULL,        -- class name: "FactRecorded", "CaseCreated", etc.
    payload          TEXT NOT NULL,        -- JSON serialization of event-specific fields
    FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE CASCADE
);
CREATE INDEX idx_events_case ON domain_events(case_id, revision);
CREATE INDEX idx_events_type ON domain_events(case_id, event_type);
```

### Table: `audit_events` (append-only)
```sql
CREATE TABLE audit_events (
    id               TEXT PRIMARY KEY,
    case_id          TEXT NOT NULL,
    action           TEXT NOT NULL,
    actor            TEXT NOT NULL,
    component_versions TEXT NOT NULL,      -- JSON: VersionBundle
    policy_result    TEXT NOT NULL,
    correlation_id   TEXT NOT NULL,
    timestamp        TEXT NOT NULL,
    FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE CASCADE
);
CREATE INDEX idx_audit_case ON audit_events(case_id, timestamp);
```

### Table: `delegation_grants`
```sql
CREATE TABLE delegation_grants (
    grant_id          TEXT NOT NULL,
    case_id           TEXT NOT NULL,
    delegatee_id      TEXT NOT NULL,
    delegated_by_owner TEXT NOT NULL,
    scope             TEXT NOT NULL,
    granted_at        TEXT NOT NULL,
    expires_at        TEXT,
    revoked           INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (case_id, grant_id),
    FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE CASCADE
);
CREATE INDEX idx_grants_delegatee ON delegation_grants(delegatee_id);
CREATE INDEX idx_grants_case ON delegation_grants(case_id, revoked);
```

### Tables: `legal_issues`, `applicable_laws`, `citations`
```sql
CREATE TABLE legal_issues (
    id              TEXT NOT NULL,
    case_id         TEXT NOT NULL,
    jurisdiction    TEXT NOT NULL,         -- Jurisdiction enum value
    timeframe       TEXT NOT NULL,
    status          TEXT NOT NULL,         -- LegalIssueStatus enum value
    alternative_classifications TEXT NOT NULL,  -- JSON array
    PRIMARY KEY (case_id, id),
    FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE CASCADE
);

CREATE TABLE applicable_laws (
    id                      TEXT NOT NULL,
    case_id                 TEXT NOT NULL,
    legal_issue_id          TEXT NOT NULL,
    authority_version       TEXT NOT NULL,
    effective_period_start  TEXT NOT NULL,
    effective_period_end    TEXT,
    applicability_rationale TEXT NOT NULL,
    PRIMARY KEY (case_id, id),
    FOREIGN KEY (case_id, legal_issue_id) REFERENCES legal_issues(case_id, id) ON DELETE CASCADE
);

CREATE TABLE citations (
    id                  TEXT NOT NULL,
    case_id             TEXT NOT NULL,
    applicable_law_id   TEXT,
    anchor_source_collection TEXT NOT NULL,
    anchor_version_id        TEXT NOT NULL,
    anchor_section           TEXT NOT NULL,
    anchor_paragraph         TEXT,
    anchor_page              INTEGER,
    verification_result      TEXT NOT NULL,  -- CitationVerificationResult enum value
    PRIMARY KEY (case_id, id),
    FOREIGN KEY (case_id, applicable_law_id) REFERENCES applicable_laws(case_id, id) ON DELETE CASCADE
);
```

### Tables: `strategies`, `timeline_events`, `trust_reports`
```sql
CREATE TABLE strategies (
    id              TEXT NOT NULL,
    case_id         TEXT NOT NULL,
    assumptions     TEXT NOT NULL,         -- JSON array
    dependencies    TEXT NOT NULL,         -- JSON array
    action_risk     TEXT NOT NULL,         -- RiskLevel enum value
    PRIMARY KEY (case_id, id),
    FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE CASCADE
);

CREATE TABLE timeline_events (
    id                  TEXT NOT NULL,
    case_id             TEXT NOT NULL,
    source              TEXT NOT NULL,
    date_certainty      TEXT NOT NULL,     -- DateCertainty enum value
    timezone            TEXT NOT NULL,     -- IANA zone string
    event_date          TEXT NOT NULL,
    computation_inputs  TEXT NOT NULL,     -- JSON (recursively frozen mapping)
    PRIMARY KEY (case_id, id),
    FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE CASCADE
);

CREATE TABLE trust_reports (
    id                  TEXT NOT NULL,
    case_id             TEXT NOT NULL,
    coverage            TEXT NOT NULL,
    freshness           TEXT NOT NULL,
    fact_completeness   TEXT NOT NULL,
    privacy             TEXT NOT NULL,
    risk                TEXT NOT NULL,     -- RiskLevel enum value
    limitations         TEXT NOT NULL,     -- JSON array
    PRIMARY KEY (case_id, id),
    FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE CASCADE
);
```

### Table: `schema_version`
```sql
CREATE TABLE schema_version (
    version     INTEGER PRIMARY KEY,
    applied_at  TEXT NOT NULL
);
```

**Definition of Done:**
- [ ] `schema.py` exports `SCHEMA_SQL` (full v001 schema as a string)
- [ ] `sql/v001_initial.sql` contains the same schema for readability
- [ ] Every domain entity has a corresponding table
- [ ] Every enum field is documented with its enum type
- [ ] JSON columns documented for Mapping/list/complex types
- [ ] Foreign keys with `ON DELETE CASCADE` for all child tables
- [ ] Indexes on `case_id` for every child table (query pattern: load Case by id → load all children)
- [ ] No SQLite-specific types that break portability (use TEXT for timestamps, INTEGER for booleans)

---

## TASK 3: Migration System

**Files:**
- `packages/database/migrations.py` (new)
- `packages/database/migrations/v001_initial.py` (new)

**Dependencies:** Task 2

**What to build:**
A forward-only migration runner using `PRAGMA user_version` for version tracking.

```python
# migrations.py
class MigrationRunner:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def current_version(self) -> int:
        return self.conn.execute("PRAGMA user_version").fetchone()[0]

    def run_pending(self) -> list[int]:
        """Run all pending migrations. Returns list of versions applied."""
        applied = []
        for migration in MIGRATIONS:
            if migration.version > self.current_version():
                migration.apply(self.conn)
                self.conn.execute(f"PRAGMA user_version = {migration.version}")
                self.conn.execute(
                    "INSERT INTO schema_version (version, applied_at) VALUES (?, ?)",
                    (migration.version, datetime.now(timezone.utc).isoformat())
                )
                self.conn.commit()
                applied.append(migration.version)
        return applied

# migrations/v001_initial.py
class MigrationV001:
    version = 1
    def apply(self, conn):
        conn.executescript(SCHEMA_SQL)
```

**Definition of Done:**
- [ ] `MigrationRunner.run_pending()` creates all tables on a fresh DB
- [ ] `PRAGMA user_version` tracks applied version
- [ ] `schema_version` table records each migration with timestamp
- [ ] Re-running `run_pending()` on an already-migrated DB is a no-op
- [ ] Migration v001 creates all tables from Task 2 schema

---

## TASK 4: Transaction Manager

**Files:**
- `packages/database/transaction.py` (new)

**Dependencies:** Task 3

**What to build:**
A Unit of Work pattern using SQLite's built-in transaction support.

```python
class UnitOfWork:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def __enter__(self):
        return self.conn

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is None:
            self.conn.commit()
        else:
            self.conn.rollback()
        # Connection NOT closed — managed by the caller (ConnectionManager)

    def commit(self):
        self.conn.commit()

    def rollback(self):
        self.conn.rollback()
```

**Definition of Done:**
- [ ] Context manager commits on clean exit, rolls back on exception
- [ ] Multiple writes in one `with UnitOfWork(conn):` block are atomic
- [ ] Does NOT close the connection (lifecycle managed by `ConnectionManager`)
- [ ] Test: insert 2 rows, raise exception, verify neither row persisted

---

## TASK 5: Optimistic Concurrency

**Files:**
- `packages/database/concurrency.py` (new)

**Dependencies:** Tasks 2, 3, 4

**What to build:**
SQL-level enforcement of `expected_revision` using `UPDATE ... WHERE revision = ?`.

```python
def update_case_revision(conn, case_id: str, expected_revision: int) -> int:
    """Atomically bump revision. Raises RevisionConflictError if mismatch."""
    cursor = conn.execute(
        "UPDATE cases SET revision = revision + 1, updated_at = ? "
        "WHERE id = ? AND revision = ?",
        (datetime.now(timezone.utc).isoformat(), case_id, expected_revision)
    )
    if cursor.rowcount == 0:
        raise RevisionConflictError(
            f"Case revision mismatch. Expected {expected_revision} for case {case_id}."
        )
    return expected_revision + 1
```

**Definition of Done:**
- [ ] `UPDATE ... WHERE revision = ?` returns 0 rows on mismatch → raises `RevisionConflictError`
- [ ] Concurrent writes (two threads, same expected_revision) — exactly one succeeds, other raises
- [ ] Test: revision bump is atomic within a `UnitOfWork`
- [ ] Test: stale revision raises `RevisionConflictError`

---

## TASK 6: Repositories

**Files:**
- `packages/database/connection.py` (new — ConnectionManager, SQLCipher setup)
- `packages/database/repositories/case_repo.py` (new)
- `packages/database/repositories/fact_repo.py` (new)
- `packages/database/repositories/evidence_repo.py` (new)
- `packages/database/repositories/draft_repo.py` (new)
- `packages/database/repositories/event_repo.py` (new)
- `packages/database/repositories/audit_repo.py` (new)
- `packages/database/repositories/delegation_repo.py` (new)
- `packages/database/repositories/legal_issue_repo.py` (new)
- `packages/database/repositories/strategy_repo.py` (new)
- `packages/database/repositories/timeline_repo.py` (new)
- `packages/database/repositories/trust_report_repo.py` (new)
- `packages/database/serializers.py` (new — entity ↔ row mapping, JSON serde for complex fields)
- `packages/database/__init__.py` (update — export concrete repos)

**Dependencies:** Tasks 1–5

**What to build:**
Concrete implementations of Task 1 interfaces. Each repository:
- Maps domain entities ↔ DB rows
- Serializes JSON columns (Provenance, VersionBundle, Mapping fields, lists)
- Preserves immutability on retrieval (re-wrap MappingProxyType via `freeze_mapping`)
- Uses `UnitOfWork` for writes
- Uses `update_case_revision` for optimistic concurrency on Case mutations

### Entity ↔ Row Mapping

| Domain Field | DB Column | Serialization |
|---|---|---|
| `Case.jurisdiction: Jurisdiction` | `jurisdiction TEXT` | `enum.value` |
| `Case.retention_state: RetentionState` | `retention_state TEXT` | `enum.value` |
| `Case.state: CaseState` | `state TEXT` | `enum.value` |
| `Fact.sensitivity: Sensitivity` | `sensitivity TEXT` | `enum.value` |
| `Fact.provenance: Provenance` | `provenance TEXT` | JSON `{source_type, source_id, timestamp}` |
| `Evidence.access_scope: AccessScope` | `access_scope TEXT` | `enum.value` |
| `Evidence.parser_state: EvidenceParserState` | `parser_state TEXT` | `enum.value` |
| `Draft.fact_bindings: Mapping[str, Any]` | `fact_bindings TEXT` | JSON (round-trip through `freeze_mapping`) |
| `Draft.placeholders: Tuple[str, ...]` | `placeholders TEXT` | JSON array → `tuple()` |
| `TimelineEvent.computation_inputs: Mapping[str, Any]` | `computation_inputs TEXT` | JSON → `freeze_mapping` |
| `TimelineEvent.timezone: str` | `timezone TEXT` | raw string (IANA zone) |
| `AuditEvent.component_versions: VersionBundle` | `component_versions TEXT` | JSON |
| `CaseEvent` (any subclass) | `domain_events` table | `event_type` = class name, `payload` = JSON of event-specific fields |
| `DelegationGrant` | `delegation_grants` table | direct column mapping; `revoked` as INTEGER 0/1 |

### ConnectionManager

```python
class ConnectionManager:
    @staticmethod
    def create_session_db(path: str, key: bytes) -> sqlite3.Connection:
        """Create encrypted SQLite connection via SQLCipher."""
        conn = sqlite3.connect(path)
        conn.execute(f"PRAGMA key = \"x'{key.hex()}'\"")
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        MigrationRunner(conn).run_pending()
        return conn

    @staticmethod
    def create_in_memory() -> sqlite3.Connection:
        """For tests — no encryption."""
        conn = sqlite3.connect(":memory:")
        conn.execute("PRAGMA foreign_keys = ON")
        MigrationRunner(conn).run_pending()
        return conn
```

**Definition of Done:**
- [ ] Every repository implements its Protocol from Task 1
- [ ] `CaseRepository.save(case, expected_revision)` uses `update_case_revision` for atomic bump
- [ ] `CaseRepository.get(case_id)` reconstructs full `Case` aggregate with all children (facts, evidence, drafts, events, audit, grants, issues, strategies, timeline, trust_reports)
- [ ] JSON serialization round-trips: entity → DB → identical entity (including `MappingProxyType` wrapping)
- [ ] Enum fields stored as `enum.value` and reconstructed as `EnumType(value)`
- [ ] SQLCipher encryption: `ConnectionManager.create_session_db` with key; reading without key fails
- [ ] `ConnectionManager.create_in_memory()` for tests (no encryption, migrations auto-run)
- [ ] No business logic in repositories — pure CRUD + mapping
- [ ] Only depends on `packages/domain` + stdlib (`sqlite3`, `json`, `dataclasses`)

---

## TASK 7: Unit Tests

**Files:**
- `packages/database/tests/__init__.py` (new)
- `packages/database/tests/test_case_repo.py` (new)
- `packages/database/tests/test_fact_repo.py` (new)
- `packages/database/tests/test_evidence_repo.py` (new)
- `packages/database/tests/test_draft_repo.py` (new)
- `packages/database/tests/test_event_repo.py` (new)
- `packages/database/tests/test_delegation_repo.py` (new)
- `packages/database/tests/test_concurrency.py` (new)
- `packages/database/tests/test_encryption.py` (new)
- `packages/database/tests/test_serializers.py` (new)
- `packages/database/tests/test_migration.py` (new)
- `packages/database/tests/test_package_boundaries.py` (new — no imports outside domain + stdlib)

**Dependencies:** Task 6

**What to build:**
Unit tests for every repository and helper. Use `ConnectionManager.create_in_memory()` for fast, isolated tests.

### Test Matrix

| Test | What it proves |
|---|---|
| `test_case_repo_save_and_get` | Save Case → get Case → identical fields |
| `test_case_repo_save_with_children` | Case with facts, evidence, drafts → reload → all children present |
| `test_case_repo_delete_tombstone` | Delete Case → `is_deleted=1`, get returns None |
| `test_fact_repo_list_by_case` | Multiple facts on one case → list returns all |
| `test_evidence_repo_quarantined` | Quarantined evidence persists with `parser_state=quarantined` |
| `test_draft_repo_fact_bindings_roundtrip` | `MappingProxyType` → JSON → `MappingProxyType` identical |
| `test_event_repo_append_and_list` | Append events → list by case → correct order by revision |
| `test_event_repo_raw_vs_redacted` | `list_raw_by_case` has source_id; `list_by_case` has `[REDACTED]` |
| `test_delegation_repo_revoke` | Save grant → revoke → `revoked=1` in DB |
| `test_concurrency_conflict` | Two concurrent saves with same expected_revision → one raises `RevisionConflictError` |
| `test_concurrency_sequential` | Sequential saves with correct expected_revision → both succeed |
| `test_encryption_without_key_fails` | Create encrypted DB → open without key → sqlite3.OperationalError |
| `test_serializers_enum_roundtrip` | Every enum: `EnumType(value)` → `value` → `EnumType(value)` |
| `test_serializers_provenance_roundtrip` | Provenance → JSON → Provenance identical |
| `test_migration_fresh_db` | Fresh DB → `run_pending()` → all tables exist |
| `test_migration_idempotent` | Run `run_pending()` twice → no error, no duplicate tables |
| `test_package_boundaries` | No imports outside `packages.domain` + stdlib |

**Definition of Done:**
- [ ] All tests pass with `PYTHONPATH=. python -m unittest discover -s packages/database/tests -v`
- [ ] Every repository has at least one round-trip test
- [ ] Immutability preserved on retrieval (verified by test, not assumed)
- [ ] Optimistic concurrency tested with both success and conflict paths
- [ ] Encryption test proves data is unreadable without key
- [ ] Import boundary test passes

---

## TASK 8: Integration Tests

**Files:**
- `packages/database/tests/test_integration.py` (new)

**Dependencies:** Task 7

**What to build:**
End-to-end tests that exercise the full Case lifecycle through the persistence layer.

### Test Scenarios

```python
def test_full_case_lifecycle_roundtrip():
    """Create Case → record fact → confirm → attach evidence → delete → reload → verify identical."""
    # 1. Create Case
    case = Case(id="case-int-1", owner="user-1", jurisdiction=Jurisdiction.IN_DL, ...)
    case_repo.save(case, expected_revision=1)

    # 2. Record a fact
    case.record_fact(fact, expected_revision=1, ...)
    case_repo.save(case, expected_revision=1)

    # 3. Confirm the fact
    case.confirm_fact("fact-1", expected_revision=2, actor=owner, ...)
    case_repo.save(case, expected_revision=2)

    # 4. Attach evidence
    case.attach_evidence(evidence, expected_revision=3, ...)
    case_repo.save(case, expected_revision=3)

    # 5. Register a delegation
    case.register_delegation(grant, expected_revision=4, ...)
    case_repo.save(case, expected_revision=4)

    # 6. Reload from DB
    reloaded = case_repo.get("case-int-1")

    # 7. Verify identical state
    assert reloaded.id == case.id
    assert reloaded.state == case.state
    assert reloaded.revision == case.revision
    assert len(reloaded.facts) == len(case.facts)
    assert reloaded.facts[0].status == FactStatus.CONFIRMED
    assert len(reloaded.evidence) == 1
    assert len(reloaded.delegation_grants) == 1
    assert len(reloaded.raw_domain_events) == len(case.raw_domain_events)
    # Immutability preserved
    with pytest.raises(TypeError):
        reloaded.drafts[0].fact_bindings["x"] = "y"

def test_event_sourcing_replay():
    """Load raw events from DB → verify they reconstruct the Case state."""
    # Save Case with multiple operations
    # Load raw events
    events = event_repo.list_raw_by_case("case-int-2")
    # Verify event sequence: CaseCreated, FactRecorded, FactConfirmed, EvidenceAttached, ...
    assert isinstance(events[0], CaseCreated)
    assert any(isinstance(e, FactRecorded) for e in events)
    assert any(isinstance(e, FactConfirmed) for e in events)

def test_transaction_rollback_on_error():
    """If an operation fails mid-transaction, no partial writes persist."""
    with UnitOfWork(conn) as tx:
        case_repo.save(case, expected_revision=1)
        raise RuntimeError("simulated failure")
    # Verify Case was NOT saved
    assert case_repo.get("case-rollback") is None

def test_concurrent_writes_one_succeeds():
    """Two threads save the same Case with the same expected_revision."""
    # Thread 1: save with expected_revision=1 → succeeds
    # Thread 2: save with expected_revision=1 → raises RevisionConflictError
    # Verify final revision is 2, not 3

def test_encrypted_db_persists_across_connections():
    """Create encrypted DB → close → reopen with same key → data intact."""
    # Create, save Case, close
    # Reopen with key, get Case → identical
    # Reopen without key → fails
```

**Definition of Done:**
- [ ] Full lifecycle roundtrip test passes (create → mutate → reload → verify identical)
- [ ] Event sourcing replay test passes
- [ ] Transaction rollback test passes
- [ ] Concurrent writes test passes
- [ ] Encryption persistence test passes
- [ ] All integration tests pass with `PYTHONPATH=. python -m unittest discover -s packages/database/tests -v`

---

## Task Dependency Graph

```
Task 1 (Interfaces) ──────────────────────────────┐
                                                   ▼
Task 2 (Schema) ──────────────────────────────────►│
                                                   ▼
Task 3 (Migrations) ──────────────────────────────►│
                                                   ▼
Task 4 (Transactions) ────────────────────────────►│
                                                   ▼
Task 5 (Concurrency) ─────────────────────────────►│
                                                   ▼
Task 6 (Repositories) ────────────────────────────►│
                                                   ▼
Task 7 (Unit Tests) ──────────────────────────────►│
                                                   ▼
Task 8 (Integration Tests) ────────────────────────►DONE
```

**Implementation order:** 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8 (strict sequential; each depends on the previous).

---

## Domain Fields → DB Columns Quick Reference

| Domain Entity | Table | Key Fields → Columns |
|---|---|---|
| `Case` | `cases` | id→id, owner→owner, jurisdiction→jurisdiction (enum.value), language→language, retention_state→retention_state (enum.value), state→state (enum.value), revision→revision |
| `Fact` | `facts` | id→id, value→value, sensitivity→sensitivity (enum.value), provenance→provenance (JSON), status→status (enum.value), confidence→confidence |
| `Evidence` | `evidence` | id→id, integrity_hash→integrity_hash, origin→origin, access_scope→access_scope (enum.value), parser_state→parser_state (enum.value) |
| `Draft` | `drafts` | id→id, template_version→template_version, verification_state→verification_state (enum.value), approval_state→approval_state (enum.value), fact_bindings→fact_bindings (JSON), placeholders→placeholders (JSON array) |
| `TimelineEvent` | `timeline_events` | id→id, source→source, date_certainty→date_certainty (enum.value), timezone→timezone, event_date→event_date, computation_inputs→computation_inputs (JSON) |
| `CaseEvent` (any) | `domain_events` | event_id→event_id, case_id→case_id, revision→revision, correlation_id→correlation_id, timestamp→timestamp, schema_version→schema_version, event_type→event_type (class name), payload→payload (JSON) |
| `AuditEvent` | `audit_events` | id→id, case_id→case_id, action→action, actor→actor, component_versions→component_versions (JSON), policy_result→policy_result, correlation_id→correlation_id, timestamp→timestamp |
| `DelegationGrant` | `delegation_grants` | grant_id→grant_id, case_id→case_id, delegatee_id→delegatee_id, delegated_by_owner→delegated_by_owner, scope→scope, granted_at→granted_at, expires_at→expires_at, revoked→revoked (INTEGER 0/1) |
| `LegalIssue` | `legal_issues` | id→id, case_id→case_id, jurisdiction→jurisdiction (enum.value), timeframe→timeframe, status→status (enum.value), alternative_classifications→alternative_classifications (JSON array) |
| `ApplicableLaw` | `applicable_laws` | id→id, case_id→case_id, legal_issue_id→legal_issue_id, authority_version→authority_version, effective_period_start→effective_period_start, effective_period_end→effective_period_end, applicability_rationale→applicability_rationale |
| `Citation` | `citations` | id→id, case_id→case_id, applicable_law_id→applicable_law_id, anchor_source_collection→anchor_source_collection, anchor_version_id→anchor_version_id, anchor_section→anchor_section, anchor_paragraph→anchor_paragraph, anchor_page→anchor_page, verification_result→verification_result (enum.value) |
| `Strategy` | `strategies` | id→id, case_id→case_id, assumptions→assumptions (JSON array), dependencies→dependencies (JSON array), action_risk→action_risk (enum.value) |
| `TrustReport` | `trust_reports` | id→id, case_id→case_id, coverage→coverage, freshness→freshness, fact_completeness→fact_completeness, privacy→privacy, risk→risk (enum.value), limitations→limitations (JSON array) |
