# Handoff Report — explorer_milestone1_1

## 1. Observation
We examined Python domain structures and database schemas:
- **`packages/domain/value_objects.py`**:
  - `RiskLevel` (lines 7-11):
    ```python
    class RiskLevel(str, Enum):
        ROUTINE = "routine"
        SENSITIVE = "sensitive"
        HIGH = "high"
        EMERGENCY = "emergency"
    ```
  - `Jurisdiction` (lines 91-100):
    ```python
    class Jurisdiction(str, Enum):
        IN = "IN"
        IN_DL = "IN-DL"
        ...
        IN_RJ = "IN-RJ"
    ```
  - `RetentionState` (lines 85-89):
    ```python
    class RetentionState(str, Enum):
        STANDARD_3YR = "standard_3yr"
        EXTENDED_7YR = "extended_7yr"
        PERMANENT = "permanent"
    ```
  - `Sensitivity` (lines 73-76):
    ```python
    class Sensitivity(str, Enum):
        STANDARD = "standard"
        SENSITIVE = "sensitive"
        RESTRICTED = "restricted"
    ```
  - `AccessScope` (lines 79-82):
    ```python
    class AccessScope(str, Enum):
        CASE_PRIVATE = "case_private"
        LEGAL_AID = "legal_aid"
        PUBLIC_RECORD = "public_record"
    ```
  - `EvidenceParserState` (lines 32-35):
    ```python
    class EvidenceParserState(str, Enum):
        PENDING = "pending"
        PARSED = "parsed"
        QUARANTINED = "quarantined"
    ```
  - `VerificationState` (lines 56-59):
    ```python
    class VerificationState(str, Enum):
        PENDING = "pending"
        PASSED = "passed"
        FAILED = "failed"
    ```
  - `ApprovalState` (lines 62-64):
    ```python
    class ApprovalState(str, Enum):
        DRAFT = "draft"
        APPROVED = "approved"
    ```
  - `LegalIssueStatus` (lines 50-53):
    ```python
    class LegalIssueStatus(str, Enum):
        CANDIDATE = "candidate"
        ACTIVE = "active"
        RULED_OUT = "ruled_out"
    ```
  - `DateCertainty` (lines 38-41):
    ```python
    class DateCertainty(str, Enum):
        CERTAIN = "certain"
        APPROXIMATE = "approximate"
        ESTIMATED = "estimated"
    ```

- **`packages/domain/lifecycle.py`**:
  - `CaseState` (lines 6-15) defines case states with Title Case:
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

- **`packages/database/schema.py`**:
  - `cases.jurisdiction` (lines 34-35): `CHECK (jurisdiction IN ('IN', 'IN-DL', 'IN-MH', ... 'IN-OTHER'))`
  - `cases.retention_state` (line 38): `CHECK (retention_state IN ('active', 'standard_3yr', 'standard_7yr', 'permanent'))`
  - `cases.state` (lines 40-41): `CHECK (state IN ('open', 'intake', ...))`
  - `facts.sensitivity` (line 60): `CHECK (sensitivity IN ('standard', 'sensitive', 'highly_sensitive'))`
  - `evidence.access_scope` (line 87): `CHECK (access_scope IN ('case_private', 'case_shared', 'public'))`
  - `evidence.parser_state` (line 89): `CHECK (parser_state IN ('raw', 'parsing', 'parsed', 'quarantined', 'certified'))`
  - `drafts.verification_state` (lines 105-106): `CHECK (verification_state IN ('pending', 'in_progress', 'verified', 'failed'))`
  - `drafts.approval_state` (lines 108-109): `CHECK (approval_state IN ('draft', 'pending_review', 'approved', 'rejected'))`
  - `legal_issues.status` (lines 190-191): `CHECK (status IN ('open', 'analyzing', 'classified', 'resolved', 'escalated'))`
  - `strategies.action_risk` (line 250): `CHECK (action_risk IN ('low', 'medium', 'high', 'critical'))`
  - `timeline_events.date_certainty` (line 265): `CHECK (date_certainty IN ('certain', 'approximate', 'unknown'))`
  - `trust_reports.risk` (line 287): `CHECK (risk IN ('low', 'medium', 'high', 'critical'))`

- **`packages/domain/entities.py`**:
  - `UserGoal` (lines 31-37):
    ```python
    @dataclass(frozen=True, eq=False)
    class UserGoal:
        id: str
        source_text: str
        language: str
        intent: str
        status: UserGoalStatus
    ```

---

## 2. Logic Chain
1. By comparing the string values of domain enums in `value_objects.py` and `lifecycle.py` with the corresponding `CHECK (column IN (...))` SQL constraints in `schema.py`, we identify spelling, casing, missing, or extraneous value mismatches.
2. For instance, `CaseState.OPEN` maps to `"Open"`, but `schema.py` enforces `'open'`, resulting in a casing mismatch that will trigger an SQLite constraint violation upon saving title-cased states.
3. In `retention_state`, `extended_7yr` exists in domain enums, but SQLite requires `standard_7yr` or `active`.
4. In `user_goals`, the `UserGoal` domain entity defines its schema fields. Since a case contains `_goals: Tuple[UserGoal, ...]`, `user_goals` behaves as a child table matching existing conventions (e.g., composite PK on `(case_id, id)`, FK to `cases(id) ON DELETE RESTRICT`, and an index on `case_id`).
5. Testing requirements in `test_schema.py` follow the exact constraints verified (e.g., verifying that invalid inputs fail the SQLite insert and checking table presence in `ALL_TABLES`).

---

## 3. Caveats
No caveats. All domain enums and SQL constraints were examined, and a complete matching map was compiled.

---

## 4. Conclusion
Milestone 1 alignment requires updating the CHECK constraints in `packages/database/schema.py` to match the exact string values defined in Python enums, adding the `user_goals` child table schema and index, and updating unit tests in `packages/database/tests/test_schema.py` to target the corrected values.

---

## 5. Verification Method
- **Verification Commands**: Run the database test suite using `pytest packages/database/tests/test_schema.py` (once implemented by the next agent).
- **Files to Inspect**: Verify the proposed corrections are applied to `packages/database/schema.py` and corresponding test additions/adjustments are present in `packages/database/tests/test_schema.py`.
- **Invalidation Condition**: If domain enum values change or a new state transition is introduced, the database CHECK constraints will fail to align, triggering a test failure.
