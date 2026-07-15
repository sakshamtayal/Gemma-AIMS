# Detailed Audit Report: Task 6 Repository and Serialization

This audit report evaluates the database repository implementations under `packages/database/repositories/`, the schema under `packages/database/schema.py`, and the serializers under `packages/database/serializers.py` compared against domain entities and value objects under `packages/domain/`.

---

## 1. Critical Design & Structural Gaps

### 1.1 Case Aggregate Child Attribute Mapping Gaps
Several key attributes of domain entities and aggregates are completely unpersisted on `save()` and defaulted to empty collections on `get()`, leading to permanent data loss:

1. **`Case._goals` is unpersisted:**
   - **Domain Definition:** `Case._goals` is a `Tuple[UserGoal, ...]` (defined in `packages/domain/entities.py`, lines 327, 373).
   - **Repository Omission:** In `SQLiteCaseRepository.save()`, `case.goals` (or `_goals`) is never written to the database. No `goals` or `user_goals` table is referenced or populated.
   - **Deserialization Omission:** In `SQLiteCaseRepository.get()`, `_goals` is never loaded from the database, meaning restored cases always have an empty `goals` list.

2. **`LegalIssue.considered_laws` is unpersisted:**
   - **Domain Definition:** `LegalIssue.considered_laws` is a `Tuple[ApplicableLaw, ...]` (defined in `packages/domain/entities.py`, line 140).
   - **Repository Omission:** The repository's issue serialization writes only top-level fields (e.g., `id`, `jurisdiction`, `timeframe`, `status`). Although tables like `applicable_laws` and `citations` exist in the SQLite schema (`packages/database/schema.py`), they are never written or queried by the repository implementation.
   - **Deserialization Omission:** Reconstructed `LegalIssue` instances have their `considered_laws` attribute left as an empty tuple.

3. **`Strategy.citations` is unpersisted:**
   - **Domain Definition:** `Strategy.citations` is a `Tuple[Citation, ...]` (defined in `packages/domain/entities.py`, line 158).
   - **Repository Omission:** `SQLiteCaseRepository` saves only `id`, `assumptions`, `dependencies`, and `action_risk` for strategies. Citations are completely omitted from read/write pathways, defaulting to an empty tuple upon load.

4. **Redundant Schema Columns (`facts.superseded_by_id`):**
   - The `facts` table in `packages/database/schema.py` defines a `superseded_by_id` column and associated foreign key.
   - This attribute is not present in the frozen domain `Fact` class and is never loaded or saved, making it dead schema.

### 1.2 Absence of Insert Path for New Case Aggregates
- In `SQLiteCaseRepository.save()`, the persistence pipeline begins by calling `bump_case_revision`, which attempts an `UPDATE` command to increment the revision number.
- The save logic itself only executes `UPDATE cases SET state = ? ... WHERE id = ?`.
- There is **no SQL insert path** (`INSERT INTO cases ...`) defined for brand-new `Case` aggregates.
- Consequently, trying to persist a new case from scratch through the public repository API raises `RevisionConflictError` because the row does not exist. (In integration tests, this is bypassed by manually inserting rows directly using SQL before calling the repository).

---

## 2. Serialization & Crash Risks

### 2.1 Nested Frozen Mapping Serialization Crash
- **Serializer Implementation:**
  ```python
  def serialize_frozen_mapping(m: Mapping[str, Any]) -> str:
      return json.dumps(dict(m), default=_json_default)
  ```
- **The Issue:** The domain model uses recursive freezing (producing nested `MappingProxyType` objects). The standard `dict(m)` cast only converts the outer mapping, leaving nested values as `MappingProxyType`. Since `json.dumps` does not know how to serialize `mappingproxy`, it raises `TypeError: Object of type mappingproxy is not JSON serializable`.

### 2.2 Nested Dataclass Serialization Crash
- **Serializer Implementation:**
  `packages/database/serializers.py` contains a helper `_dataclass_to_dict` that construct a field dictionary from a dataclass.
- **The Issue:** It does not recursively convert nested dataclasses. When serializing complex structures (such as events or audit trails that wrap sub-objects), `json.dumps` encounters raw nested dataclass instances and crashes with `TypeError`.

---

## 3. SQLite CHECK Constraint & Domain Enum Mismatches

There is an extensive mismatch between the serialized string representation of domain enums and the values allowed by SQLite `CHECK` constraints. Storing these valid domain states raises `sqlite3.IntegrityError`, whereas loading alternate values from the database crashes the Python deserialization layer with `ValueError`.

| Enum Class | Python Domain Values (Serialized String) | SQLite CHECK Constraint Values | Conflict Behavior |
|---|---|---|---|
| `RiskLevel` | `"routine"`, `"sensitive"`, `"high"`, `"emergency"` | `'low'`, `'medium'`, `'high'`, `'critical'` | **Write Failure:** `"routine"`, `"sensitive"`, or `"emergency"` violates constraint. |
| `Sensitivity` | `"standard"`, `"sensitive"`, `"restricted"` | `'standard'`, `'sensitive'`, `'highly_sensitive'` | **Write Failure:** `"restricted"` violates constraint. |
| `DateCertainty` | `"certain"`, `"approximate"`, `"estimated"` | `'certain'`, `'approximate'`, `'unknown'` | **Write Failure:** `"estimated"` violates constraint. |
| `VerificationState` | `"pending"`, `"passed"`, `"failed"` | `'pending'`, `'in_progress'`, `'verified'`, `'failed'` | **Two-way Failure:** `"passed"` violates constraint. Loading `'in_progress'` or `'verified'` raises `ValueError`. |
| `ApprovalState` | `"draft"`, `"approved"` | `'draft'`, `'pending_review'`, `'approved'`, `'rejected'` | **Read Failure:** Loading `'pending_review'` or `'rejected'` raises `ValueError`. |
| `AccessScope` | `"case_private"`, `"legal_aid"`, `"public_record"` | `'case_private'`, `'case_shared'`, `'public'` | **Two-way Failure:** `"legal_aid"` or `"public_record"` violates constraint. Loading `'case_shared'` or `'public'` raises `ValueError`. |
| `RetentionState` | `"standard_3yr"`, `"extended_7yr"`, `"permanent"` | `'active'`, `'standard_3yr'`, `'standard_7yr'`, `'permanent'` | **Write Failure:** `"extended_7yr"` violates constraint. |

---

## 4. DateTime UTC & Chronological Inconsistencies

1. **UTC Offset Conversion Failure:**
   - The serializer `serialize_datetime(dt)` only adds UTC timezone info if the datetime is naive.
   - If a datetime with a non-UTC offset (e.g. `+05:30`) is provided, it is returned as-is.
   - Since SQLite queries sort dates lexicographically using text comparison, mixed offsets (e.g., `2026-07-15T12:00:00+05:30` vs `2026-07-15T08:00:00+00:00`) break chronological indexing and ordering.

2. **Inconsistent DB Formats:**
   - SQLite-generated timestamps (e.g. using `datetime('now')`) use a space separator and lack timezone offsets (e.g., `2026-07-15 10:35:57`).
   - Python-generated ISO strings use a `T` separator and timezone offsets (e.g., `2026-07-15T10:35:57+00:00`), leading to disjoint representation styles.

---

## 5. Operations & Idempotency Gaps

1. **Missing Pending/Failed Status Tracking:**
   - The SQLite schema defines statuses `'pending'`, `'completed'`, and `'failed'` for the `operations` table.
   - The repository code only queries and writes `'completed'` operations. It never writes `'pending'` on lock acquisition or `'failed'` on transaction aborts.

2. **Non-Historical Result Cache:**
   - Upon encountering a duplicate idempotency key, the repository does `self.get(case.id)` and returns the latest case state.
   - If other intermediate transactions have modified the case state in the meantime, the caller receives the *current/latest* state of the Case instead of the *historical* state resulting from the specific command associated with that idempotency key.
