# Audit Report: Database Repositories and Serializers

This report presents a thorough read-only code audit of the database repository implementations under `packages/database/repositories/`, the schema under `packages/database/schema.py`, and the serializers in `packages/database/serializers.py` compared against domain entities and value objects under `packages/domain/`.

---

## 1. Observation

### 1.1 `Case` Attribute Mapping Gaps
1. **`Case._goals` is unpersisted:**
   In `packages/domain/entities.py` (lines 327, 373):
   ```python
   _goals: Tuple[UserGoal, ...] = field(default_factory=tuple)
   ...
   @property
   def goals(self) -> List[UserGoal]: return list(self._goals)
   ```
   In `packages/database/schema.py` and `packages/database/repositories/case_repo.py`:
   - No database table exists for `goals` or `user_goals`.
   - In `SQLiteCaseRepository.save()`, `case.goals` (or `_goals`) is never referenced or written.
   - In `SQLiteCaseRepository.get()`, `case._goals` is never loaded or assigned (defaults to empty tuple).

2. **`LegalIssue.considered_laws` is unpersisted:**
   In `packages/domain/entities.py` (line 140):
   ```python
   considered_laws: Tuple[ApplicableLaw, ...] = field(default_factory=tuple)
   ```
   In `packages/database/repositories/case_repo.py` (`_load_issues` and `_replace_children`):
   - Legal issue serialization writes only `id`, `jurisdiction`, `timeframe`, `status`, and `alternative_classifications`.
   - The tables `applicable_laws` and `citations` defined in the SQLite schema (`schema.py` lines 107-125) are never read or written by `CaseRepository`.
   - Reconstructed `LegalIssue` instances have their `considered_laws` attribute left as an empty tuple.

3. **`Strategy.citations` is unpersisted:**
   In `packages/domain/entities.py` (line 158):
   ```python
   citations: Tuple[Citation, ...] = field(default_factory=tuple)
   ```
   In `packages/database/repositories/case_repo.py` (`_load_strategies` and `_replace_children`):
   - Strategy serialization writes only `id`, `assumptions`, `dependencies`, and `action_risk` (line 159).
   - Strategy citations are never saved or loaded, defaulting to an empty tuple.

4. **Redundant schema column (`facts.superseded_by_id`):**
   In `packages/database/schema.py` (lines 34, 37):
   ```sql
   superseded_by_id TEXT,
   ...
   FOREIGN KEY (case_id,superseded_by_id) REFERENCES facts(case_id,id)
   ```
   This column is not present in the domain `Fact` class (`packages/domain/entities.py` lines 49-56) and is never loaded or written by `CaseRepository`.

5. **No Insert Path for Cases:**
   In `packages/database/repositories/case_repo.py` (`save` method lines 87-101):
   - Every write starts by calling `bump_case_revision`, which executes:
     `UPDATE cases SET revision = revision + 1 WHERE id = ? AND revision = ?`
   - It later runs `UPDATE cases SET state=?, ... WHERE id=?`
   - There is no `INSERT INTO cases` command.
   - Consequently, saving a brand new `Case` aggregate directly through `CaseRepository.save` fails with `RevisionConflictError` because the case row does not yet exist. In integration tests (`test_repositories.py` line 96), test cases are pre-seeded by executing manual SQL insertions directly into the SQLite connection prior to calling `save()`.

---

### 1.2 Serialization Failures on Nested/Complex Objects

1. **Failure on Nested Frozen Mappings:**
   In `packages/database/serializers.py` (lines 161-163):
   ```python
   def serialize_frozen_mapping(m: Mapping[str, Any]) -> str:
       return json.dumps(dict(m), default=_json_default)
   ```
   If a mapping is recursively frozen via `freeze_mapping`, nested dicts are converted to `MappingProxyType`. `dict(m)` only casts the top-level mapping to a standard dict. The inner `MappingProxyType` objects remain, causing `json.dumps` to fail.
   *Verification Output:* Running Python with a nested mapping proxy raises:
   `TypeError: Cannot serialize mappingproxy`

2. **Failure on Nested Dataclasses inside JSON structures:**
   In `packages/database/serializers.py` (lines 79-90):
   ```python
   def _dataclass_to_dict(obj: Any) -> dict:
       # ... non-recursive field dictionary construction ...
   ```
   If a dataclass contains nested dataclasses (e.g., in payloads of event/audit logs or custom JSON fields), `_dataclass_to_dict` leaves nested dataclasses unconverted. This triggers a `TypeError` on serialization when `json.dumps` attempts to process them.
   *Verification Output:* Running Python with a nested dataclass raises:
   `TypeError: Cannot serialize Child`

---

### 1.3 Severe Enum/SQLite Constraint Mismatches

There are major mismatches between Python domain `Enum` string values and SQLite database `CHECK` constraints. Any write using a mismatched domain value raises a `sqlite3.IntegrityError`, and reading non-matching values from the DB raises `ValueError` during deserialization.

| Enum Class | Python Domain Values (Serialized String) | SQLite CHECK Constraint Values | Conflict Behavior |
|---|---|---|---|
| `RiskLevel` | `"routine"`, `"sensitive"`, `"high"`, `"emergency"` | `'low'`, `'medium'`, `'high'`, `'critical'` | **Write Failure:** Saving `"routine"`, `"sensitive"`, or `"emergency"` (on `Strategy.action_risk` or `TrustReport.risk`) violates DB constraint. |
| `Sensitivity` | `"standard"`, `"sensitive"`, `"restricted"` | `'standard'`, `'sensitive'`, `'highly_sensitive'` | **Write Failure:** Saving `"restricted"` violates DB constraint. |
| `DateCertainty` | `"certain"`, `"approximate"`, `"estimated"` | `'certain'`, `'approximate'`, `'unknown'` | **Write Failure:** Saving `"estimated"` violates DB constraint. |
| `VerificationState` | `"pending"`, `"passed"`, `"failed"` | `'pending'`, `'in_progress'`, `'verified'`, `'failed'` | **Two-way Failure:** Saving `"passed"` violates DB constraint. Loading `'in_progress'` or `'verified'` from DB raises `ValueError`. |
| `ApprovalState` | `"draft"`, `"approved"` | `'draft'`, `'pending_review'`, `'approved'`, `'rejected'` | **Read Failure:** Loading `'pending_review'` or `'rejected'` from DB raises `ValueError`. |
| `AccessScope` | `"case_private"`, `"legal_aid"`, `"public_record"` | `'case_private'`, `'case_shared'`, `'public'` | **Two-way Failure:** Saving `"legal_aid"` or `"public_record"` violates DB constraint. Loading `'case_shared'` or `'public'` raises `ValueError`. |
| `RetentionState` | `"standard_3yr"`, `"extended_7yr"`, `"permanent"` | `'active'`, `'standard_3yr'`, `'standard_7yr'`, `'permanent'` | **Write Failure:** Saving `"extended_7yr"` violates DB constraint. |

---

### 1.4 Date/Time UTC Normalization and Formatting Issues
1. **Timezone Offset Preservation:**
   In `packages/database/serializers.py` (lines 41-45):
   ```python
   def serialize_datetime(dt: datetime) -> str:
       if dt.tzinfo is None:
           dt = dt.replace(tzinfo=timezone.utc)
       return dt.isoformat()
   ```
   If a timezone-aware datetime with a non-UTC offset (e.g., `+05:30`) is provided, `serialize_datetime` returns it as-is without converting it to UTC.
   Since SQLite database queries sort ISO-8601 strings lexicographically, non-UTC strings (like `2026-07-15T12:00:00+05:30`) do not sort correctly relative to UTC strings (like `2026-07-15T08:00:00+00:00`), breaking chronological indexing.

2. **Inconsistent Database DateTime Formats:**
   - Database entries written by SQLite commands (e.g. `datetime('now')` in facts and audit trails) are formatted with a space separator and no timezone offset (e.g., `2026-07-15 10:35:57`).
   - Entries written by Python (e.g. `updated_at` in cases or serialized datetime lists) are formatted with a `T` separator and tz offset (e.g., `2026-07-15T10:35:57+00:00`).

---

### 1.5 Idempotency Logic Gaps
1. **No 'Pending' or 'Failed' States Written:**
   The `operations` schema allows `'pending'`, `'completed'`, and `'failed'` for operation status (line 166 in `schema.py`).
   However, `CaseRepository.save` only queries and inserts `'completed'` status. It never writes `'pending'` at the beginning or `'failed'` upon rollback.
   This means that while transaction locks protect execution, there is no application-level detection or locking of duplicate/replay requests while they are active.

2. **Cached Result Returns Latest Rather Than Historical State:**
   ```python
   stored = self._conn.execute(
       "SELECT 1 FROM operations WHERE case_id=? AND idempotency_key=? AND status='completed'",
       (case.id, idempotency_key),
   ).fetchone()
   if stored:
       return self.get(case.id)
   ```
   If a client submits a duplicate write with an identical idempotency key, the repository performs `self.get(case.id)` to return the case.
   If a subsequent modification (by a different user/command) has advanced the Case to a newer revision, this cached read returns the *latest* aggregate state instead of the state resulting from the specific historical operation.

---

## 2. Logic Chain

1. **Mapping Gaps:** A domain entity's attributes (such as `_goals`, `considered_laws`, `Strategy.citations`) must be fully serialized to and reconstructed from the database to avoid state loss.
   - **Observation:** `_goals` is absent in schema & mapper; `considered_laws` / `Strategy.citations` are omitted in repository SQL statements.
   - **Conclusion:** These attributes are lost forever upon saving.

2. **Case Creation Defect:** A repository's `save()` method should be capable of saving a newly instantiated aggregate.
   - **Observation:** `bump_case_revision` and case persistence utilize `UPDATE` commands without an `INSERT` path.
   - **Conclusion:** It is impossible to persist a new case from scratch through the repository's save API.

3. **Immutability Serialization Crash:** The domain model uses recursively frozen objects to enforce safety, resulting in nested `MappingProxyType` attributes.
   - **Observation:** `json.dumps(dict(m))` in `serialize_frozen_mapping` converts only the top-level mapping to a dict, leaving child mapping proxies as-is. `json.dumps` throws `TypeError` when it encounters `MappingProxyType`.
   - **Conclusion:** Saving frozen structures with nested dictionaries (like draft bindings) crashes the system at runtime.

4. **Enum SQLite Failures:** Any string stored in a column with an SQLite `CHECK` constraint must match the constraint list exactly.
   - **Observation:** Python Enums (`RiskLevel`, `Sensitivity`, `DateCertainty`, `VerificationState`, `AccessScope`, `RetentionState`) use values that are disjoint from or name-mismatched with the strings in their respective database `CHECK` constraints.
   - **Conclusion:** Attempting to persist these valid domain values triggers constraint violation crashes (`sqlite3.IntegrityError`).

---

## 3. Caveats

- **Read-Only Scope:** This investigation is strictly read-only. No modifications have been made to correct the issues.
- **SQLite Capabilities:** Although SQLite check constraints are highly restrictive, they are only active if constraints are enforced. If PRAGMA foreign keys or constraints are disabled globally, writes might succeed but deserialization will crash with `ValueError` due to invalid Enum string mapping.

---

## 4. Conclusion

The current implementation of repositories and serializers contains critical design issues:
1. **Data Loss Gaps:** Complete omission of `goals`, strategy citations, and legal issue applicable laws.
2. **Crash Vectors:** High risk of serialization crashes due to nested mapping proxy freezing, and database integrity failures due to severe discrepancies between Python enums and SQLite `CHECK` constraints.
3. **API Gaps:** Absence of an insertion path for new `Case` entities within `CaseRepository.save`.

---

## 5. Verification Method

To verify these findings, execute the following test scripts:

1. **Verify Nested Frozen Mapping Crash:**
   ```bash
   python3 -c "
   from packages.domain.immutability import freeze_mapping
   from packages.database.serializers import serialize_frozen_mapping
   m = freeze_mapping({'nested': {'key': 'value'}})
   serialize_frozen_mapping(m)
   "
   ```
   *Expected result:* `TypeError: Cannot serialize mappingproxy`

2. **Verify Nested Dataclass Crash:**
   ```bash
   python3 -c "
   from dataclasses import dataclass
   from packages.database.serializers import serialize_json
   @dataclass
   class C: name: str
   @dataclass
   class P: child: C
   serialize_json(P(C('a')))
   "
   ```
   *Expected result:* `TypeError: Cannot serialize C`

3. **Verify SQLite CHECK Constraint Errors:**
   Inspect the list of valid Python Enum strings in `packages/domain/value_objects.py` against constraint check expressions in `packages/database/schema.py`.
