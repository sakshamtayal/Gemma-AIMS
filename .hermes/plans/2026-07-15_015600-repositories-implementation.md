# Repository Implementations (Task 6) Plan

> **For Hermes:** Use the subagent-driven-development skill to implement this plan task-by-task.

**Goal:** Build the complete database repository layer to faithfully map, serialize, persist, and round-trip the frozen Case aggregate, Sessions, the Corpus, and append-only Event streams between memory and SQLite while strictly enforcing optimistic concurrency, atomicity, deep immutability, and boundary rules.

**Architecture:** Standardized data-mappers executing SQL statements under the Transaction Manager's shared execution context. Deep entity-mapping restores immutable nested dictionaries (MappingProxyType) and collections (FrozenSets) seamlessly without business logic leaks.

**Tech Stack:** Python 3.11+ standard library `sqlite3`, `json`, and the frozen `packages/domain` and `packages/database` core modules.

---

## 1. Atomic Implementation Checklist

*   **Task 6.1: Serialize and Deserialize Value Objects & JSON Projections**
    *   Create a dedicated translation layer (`serializers.py`) mapping domain enums, primitives, complex value objects (`Provenance`, `VersionBundle`, `ConsentGrant`), and nested dictionaries (`MappingProxyType` via `freeze_mapping`) to robust DB TEXT/JSON column configurations.
*   **Task 6.2: Build read-only CorpusRepository**
    *   Implement the public `CorpusRepository` mapping statutory sections, constitutional articles, and template release metadata from a signed SQLite corpus connection opened exclusively in read-only mode (`SQLITE_OPEN_READONLY`).
*   **Task 6.3: Build SessionRepository**
    *   Implement `SessionRepository` to execute CRUD operations on active sessions and `ConsentGrant` mappings, fully isolated from Case cascade deletions.
*   **Task 6.4: Implement Append-Only Event Store Repositories**
    *   Implement read-only `EventRepository` and structurally append-only `AuditEventRepository`. Enforce that `EventRepository` returns redacted copies of events (`redact()`) for external consumers.
*   **Task 6.5: Implement Case Child Mappers (Private Helpers)**
    *   Implement private SQL child mappers (`SQLiteFactMapper`, `SQLiteEvidenceMapper`, `SQLiteDraftMapper`, `SQLiteDelegationMapper`, etc.) to translate child rows to child entities under the same connection and active unit of work transaction.
*   **Task 6.6: Implement CaseRepository Load (Eager Hydration)**
    *   Build `CaseRepository.get(case_id)` to eagerly load Case headers, run batch queries for children, recursively freeze nested properties, and assemble the fully hydrated Case aggregate.
*   **Task 6.7: Implement CaseRepository Save (CAS Write Transaction)**
    *   Build `CaseRepository.save(case, expected_revision, idempotency_key)` to begin a write transaction, enforce optimistic compare-and-swap, insert/update Case projections, append domain and audit events, and persist idempotency records.

---

## 2. Files to Create or Modify

*   Create: `packages/database/serializers.py` (Value Object and JSON serializers/deserializers)
*   Create: `packages/database/repositories/` (Private folder hosting specific components)
*   Create: `packages/database/repositories/case_repo.py` (`CaseRepository` implementation)
*   Create: `packages/database/repositories/session_repo.py` (`SessionRepository` implementation)
*   Create: `packages/database/repositories/corpus_repo.py` (`CorpusRepository` implementation)
*   Create: `packages/database/repositories/event_repo.py` (`EventRepository` implementation)
*   Create: `packages/database/repositories/audit_repo.py` (`AuditEventRepository` implementation)
*   Modify: `packages/database/__init__.py` (Wire and export the 5 concrete repositories)
*   Create: `packages/database/tests/test_repositories.py` (Full serialization, eager hydration, rollback, deduplication, and repository suite)

---

## 3. Tests Required

*   `test_serializer_preserves_immutable_nested_mappings`: Asserts that nested mappings in `Draft.fact_bindings` and `TimelineEvent.computation_inputs` are correctly serialized to JSON and deserialized back into structurally identical `MappingProxyType` instances.
*   `test_corpus_repository_readonly_enforcement`: Directs a write statement to `CorpusRepository` and asserts it raises `sqlite3.ReadOnlyError` or is blocked at connection initialization.
*   `test_session_repository_crud_lifecycle`: Verifies session creation, lookup, and deletion do not interfere with or cascade-delete Case entities.
*   `test_event_repository_redaction`: Verifies `EventRepository.list_by_case` correctly applies `.redact()` on PII fields (Fact values, Provenance source IDs), returning redacted representations.
*   `test_case_repository_eager_hydrate_all_child_entities`: Asserts that `CaseRepository.get` loads a Case header and aggregates every associated Fact, Evidence, Draft, and Delegation records in a single transactional step without N+1 query loops.
*   `test_case_repository_save_optimistic_concurrency`: Asserts that `save()` enforces compare-and-swap on cases.revision, allowing exactly one commit when concurrent saves execute with identical expected revisions.
*   `test_case_repository_idempotent_key_save_bypasses_replay`: Verifies that saving with a duplicate `idempotency_key` returns the previously stored Case state and revision without re-executing any SQL mutation steps.
*   `test_atomic_rollback_on_failed_child_write`: Asserts that if saving a child table row (e.g. invalid status violating CHECK constraints) fails, no partial Case changes or events are committed.

---

## 4. Expected Completion Criteria

*   The five public contracts (`CaseRepository`, `SessionRepository`, `CorpusRepository`, `EventRepository`, `AuditEventRepository`) are fully implemented and export cleanly from `packages/database`.
*   All child mappers are completely hidden inside `packages/database` and cannot be imported or called separately.
*   Repositories round-trip all primitive, enum, and frozen collections (`FrozenSet`, immutable tuple, `MappingProxyType`) exactly, preserving strict structural domain invariants.
*   Tombstone deletion (setting `is_deleted=1`, logging a `CaseDeleted` event, writing an Audit Event, advancing revision) is fully supported during Case saves without issuing SQL DELETE statements.
*   The entire test harness under `packages/database/tests/` passes cleanly (100% of the newly added repository test suite plus all pre-existing schema and migration tests).
