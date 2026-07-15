# Handoff Report: Milestone 1 — Enum & Child Schema Alignment

## 1. Observation

Direct observations of enums in `packages/domain/value_objects.py` and `packages/domain/lifecycle.py`, and the SQLite schema constraints in `packages/database/schema.py`:

### Jurisdiction
- **Domain Class**: `packages/domain/value_objects.py` lines 91–100:
  ```python
  class Jurisdiction(str, Enum):
      IN = "IN"
      IN_DL = "IN-DL"
      IN_MH = "IN-MH"
      IN_KA = "IN-KA"
      IN_TN = "IN-TN"
      IN_WB = "IN-WB"
      IN_GJ = "IN-GJ"
      IN_UP = "IN-UP"
      IN_RJ = "IN-RJ"
  ```
- **Schema CHECK**: `packages/database/schema.py` lines 34–35 and 185–187:
  ```sql
  CHECK (jurisdiction IN ('IN', 'IN-DL', 'IN-MH', 'IN-KA', 'IN-TN',
                          'IN-WB', 'IN-GJ', 'IN-UP', 'IN-RJ', 'IN-OTHER'))
  ```

### RetentionState
- **Domain Class**: `packages/domain/value_objects.py` lines 85–89:
  ```python
  class RetentionState(str, Enum):
      STANDARD_3YR = "standard_3yr"
      EXTENDED_7YR = "extended_7yr"
      PERMANENT = "permanent"
  ```
- **Schema CHECK**: `packages/database/schema.py` line 38:
  ```sql
  CHECK (retention_state IN ('active', 'standard_3yr', 'standard_7yr', 'permanent'))
  ```

### CaseState
- **Domain Class**: `packages/domain/lifecycle.py` lines 6–15:
  ```python
  class CaseState(str, Enum):
      OPEN = "Open"
      INTAKE = "Intake"
      RESEARCHING = "Researching"
      PLANNING = "Planning"
      DRAFTING = "Drafting"
      REVIEW = "Review"
      CLOSED = "Closed"
      ARCHIVED = "Archived"
      ESCALATED = "Escalated"
  ```
- **Schema CHECK**: `packages/database/schema.py` lines 40–41:
  ```sql
  CHECK (state IN ('open', 'intake', 'researching', 'planning',
                   'drafting', 'review', 'closed', 'escalated', 'archived'))
  ```

### Sensitivity
- **Domain Class**: `packages/domain/value_objects.py` lines 73–76:
  ```python
  class Sensitivity(str, Enum):
      STANDARD = "standard"
      SENSITIVE = "sensitive"
      RESTRICTED = "restricted"
  ```
- **Schema CHECK**: `packages/database/schema.py` line 60:
  ```sql
  CHECK (sensitivity IN ('standard', 'sensitive', 'highly_sensitive'))
  ```

### AccessScope
- **Domain Class**: `packages/domain/value_objects.py` lines 79–82:
  ```python
  class AccessScope(str, Enum):
      CASE_PRIVATE = "case_private"
      LEGAL_AID = "legal_aid"
      PUBLIC_RECORD = "public_record"
  ```
- **Schema CHECK**: `packages/database/schema.py` line 87:
  ```sql
  CHECK (access_scope IN ('case_private', 'case_shared', 'public'))
  ```

### EvidenceParserState
- **Domain Class**: `packages/domain/value_objects.py` lines 32–35:
  ```python
  class EvidenceParserState(str, Enum):
      PENDING = "pending"
      PARSED = "parsed"
      QUARANTINED = "quarantined"
  ```
- **Schema CHECK**: `packages/database/schema.py` line 89:
  ```sql
  CHECK (parser_state IN ('raw', 'parsing', 'parsed', 'quarantined', 'certified'))
  ```

### VerificationState
- **Domain Class**: `packages/domain/value_objects.py` lines 56–59:
  ```python
  class VerificationState(str, Enum):
      PENDING = "pending"
      PASSED = "passed"
      FAILED = "failed"
  ```
- **Schema CHECK**: `packages/database/schema.py` lines 105–106:
  ```sql
  CHECK (verification_state IN ('pending', 'in_progress',
                                 'verified', 'failed'))
  ```

### ApprovalState
- **Domain Class**: `packages/domain/value_objects.py` lines 62–64:
  ```python
  class ApprovalState(str, Enum):
      DRAFT = "draft"
      APPROVED = "approved"
  ```
- **Schema CHECK**: `packages/database/schema.py` lines 108–109:
  ```sql
  CHECK (approval_state IN ('draft', 'pending_review',
                            'approved', 'rejected'))
  ```

### LegalIssueStatus
- **Domain Class**: `packages/domain/value_objects.py` lines 50–53:
  ```python
  class LegalIssueStatus(str, Enum):
      CANDIDATE = "candidate"
      ACTIVE = "active"
      RULED_OUT = "ruled_out"
  ```
- **Schema CHECK**: `packages/database/schema.py` lines 190–191:
  ```sql
  CHECK (status IN ('open', 'analyzing', 'classified',
                    'resolved', 'escalated'))
  ```

### RiskLevel
- **Domain Class**: `packages/domain/value_objects.py` lines 7–11:
  ```python
  class RiskLevel(str, Enum):
      ROUTINE = "routine"
      SENSITIVE = "sensitive"
      HIGH = "high"
      EMERGENCY = "emergency"
  ```
- **Schema CHECK**: `packages/database/schema.py` lines 250 (action_risk) and 287 (risk):
  ```sql
  CHECK (action_risk IN ('low', 'medium', 'high', 'critical'))
  CHECK (risk IN ('low', 'medium', 'high', 'critical'))
  ```

### DateCertainty
- **Domain Class**: `packages/domain/value_objects.py` lines 38–41:
  ```python
  class DateCertainty(str, Enum):
      CERTAIN = "certain"
      APPROXIMATE = "approximate"
      ESTIMATED = "estimated"
  ```
- **Schema CHECK**: `packages/database/schema.py` line 265:
  ```sql
  CHECK (date_certainty IN ('certain', 'approximate', 'unknown'))
  ```

### UserGoal Entity
- **Domain Entity**: `packages/domain/entities.py` lines 31–37:
  ```python
  @dataclass(frozen=True, eq=False)
  class UserGoal:
      """Desired outcome stated by the citizen. Never silently rewritten."""
      id: str
      source_text: str
      language: str
      intent: str
      status: UserGoalStatus
  ```

---

## 2. Logic Chain

1. **Mismatch Identification**: Comparing domain enums in `packages/domain/value_objects.py` and `packages/domain/lifecycle.py` with SQL CHECK constraints in `packages/database/schema.py` directly exposes value mismatches (e.g. `IN-OTHER` vs none, `standard_7yr` vs `extended_7yr`) and casing mismatches (e.g. `'open'` vs `'Open'`).
2. **Persistence Integrity**: Because SQLite CHECK constraints guard insertions and updates, any domain operation trying to save values matching the Domain enums (such as `CaseState.OPEN` which evaluates to `"Open"`) will fail with an `IntegrityError` due to lowercase definitions in the DB CHECK constraints (e.g., `'open'`).
3. **Database Correction Requirement**: To achieve alignment without changing the domain layer, the constraints in `packages/database/schema.py` must be rewritten to match the exact string values and casing of the Python domain enums.
4. **Child Alignment Design**: The domain entity `UserGoal` is a child of the `Case` aggregate. In accordance with database persistent layout patterns shown in other child tables (e.g. `facts`), the `user_goals` table needs to link to `cases` using a composite primary key `(case_id, id)` and a foreign key referencing `cases(id) ON DELETE RESTRICT`.
5. **Test updates**: Tests in `test_schema.py` verify that valid state values are accepted and invalid values are rejected. Aligning the schema will cause existing tests to fail because they check database-specific casing and obsolete enums. Thus, test cases must be modified to use domain-aligned values and casing, and new tests must be written to cover `user_goals` table validation.

---

## 3. Caveats

- We assumed that no external databases or other persistent repositories rely on lowercase string enums or obsolete constraints (e.g. external tools, migrations that cannot be altered).
- We did not investigate migrations, only the baseline `SCHEMA_SQL` inside `packages/database/schema.py` as it represents the single source of truth for loading test and memory databases.
- The project test runner AST dependency check fails because `packages.database.schema` is not inside `ALLOWED_PACKAGES` list inside `test_dependencies.py`. We have not modified any source code to address this failure.

---

## 4. Conclusion

1. **Corrections to schema.py**: The SQLite database CHECK constraints must be updated to align with the string representations of the domain enums.
2. **`user_goals` Schema**: A new `user_goals` table must be created with columns `id`, `case_id`, `source_text`, `language`, `intent`, and `status`, along with `idx_user_goals_case` on `case_id`.
3. **Corrections to test_schema.py**: Updates are required in `ALL_TABLES`, `REQUIRED_INDEXES`, fallback values, valid/invalid value assertions, and a new test class `TestUserGoalsTable` must be added.

---

## 5. Verification Method

Once the changes are implemented by the implementer, they can verify alignment by executing the project unit test suite:
```bash
python3 -m unittest packages/database/tests/test_schema.py
```
This test suite must pass completely.

### Invalidation Conditions:
- If domain enums are modified subsequently, the schema must be updated concurrently.
- If additional columns are added to `UserGoal`, the SQLite table `user_goals` must be updated.
