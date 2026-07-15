# Handoff Report — explorer_milestone1_3

## 1. Observation
The following source code and domain models were directly inspected:
* **`packages/domain/value_objects.py`**:
  * Line 7-11: `class RiskLevel(str, Enum): ROUTINE = "routine" \n SENSITIVE = "sensitive" \n HIGH = "high" \n EMERGENCY = "emergency"`
  * Line 32-35: `class EvidenceParserState(str, Enum): PENDING = "pending" \n PARSED = "parsed" \n QUARANTINED = "quarantined"`
  * Line 38-41: `class DateCertainty(str, Enum): CERTAIN = "certain" \n APPROXIMATE = "approximate" \n ESTIMATED = "estimated"`
  * Line 44-47: `class UserGoalStatus(str, Enum): ACTIVE = "active" \n COMPLETED = "completed" \n CANCELLED = "cancelled"`
  * Line 50-53: `class LegalIssueStatus(str, Enum): CANDIDATE = "candidate" \n ACTIVE = "active" \n RULED_OUT = "ruled_out"`
  * Line 56-59: `class VerificationState(str, Enum): PENDING = "pending" \n PASSED = "passed" \n FAILED = "failed"`
  * Line 62-65: `class ApprovalState(str, Enum): DRAFT = "draft" \n APPROVED = "approved"`
  * Line 73-76: `class Sensitivity(str, Enum): STANDARD = "standard" \n SENSITIVE = "sensitive" \n RESTRICTED = "restricted"`
  * Line 79-82: `class AccessScope(str, Enum): CASE_PRIVATE = "case_private" \n LEGAL_AID = "legal_aid" \n PUBLIC_RECORD = "public_record"`
  * Line 85-88: `class RetentionState(str, Enum): STANDARD_3YR = "standard_3yr" \n EXTENDED_7YR = "extended_7yr" \n PERMANENT = "permanent"`
  * Line 91-100: `class Jurisdiction(str, Enum): IN = "IN" \n IN_DL = "IN-DL" \n IN_MH = "IN-MH" \n IN_KA = "IN-KA" \n IN_TN = "IN-TN" \n IN_WB = "IN-WB" \n IN_GJ = "IN-GJ" \n IN_UP = "IN-UP" \n IN_RJ = "IN-RJ"`
* **`packages/domain/lifecycle.py`**:
  * Line 6-15: `class CaseState(str, Enum): OPEN = "Open" \n INTAKE = "Intake" \n RESEARCHING = "Researching" \n PLANNING = "Planning" \n DRAFTING = "Drafting" \n REVIEW = "Review" \n CLOSED = "Closed" \n ARCHIVED = "Archived" \n ESCALATED = "Escalated"`
* **`packages/domain/entities.py`**:
  * Line 31-38: `class UserGoal: id: str \n source_text: str \n language: str \n intent: str \n status: UserGoalStatus`
* **`packages/database/schema.py`**:
  * Check constraints on `jurisdiction`, `retention_state`, `state`, `sensitivity`, `access_scope`, `parser_state`, `verification_state`, `approval_state`, `status`, `action_risk`, `date_certainty`, `risk` were verified.
* **`packages/database/tests/test_schema.py`**:
  * All 34 tests pass successfully when executing `python3 -m unittest packages/database/tests/test_schema.py` but verify lowercase case state values (e.g. `'open'`).

## 2. Logic Chain
1. A comparison of each database `CHECK` constraint in `schema.py` against Python enums in `value_objects.py` and `lifecycle.py` shows a series of conflicts.
2. For instance, the domain `CaseState` specifies Title Case values (`"Open"`, `"Intake"`, etc.), but `schema.py` enforces lowercase constraints: `CHECK (state IN ('open', 'intake', ...))`.
3. In SQLite, the `IN` operator performs case-sensitive matches. An insert from the domain layer (Title Case) will fail the check constraint (lowercase).
4. Similarly, columns like `retention_state`, `sensitivity`, `access_scope`, `parser_state`, `verification_state`, `approval_state`, `status` on `legal_issues`, `action_risk`, `date_certainty`, and `risk` on `trust_reports` have distinct value mismatches, including different statuses or out-of-date enum names (e.g. `'standard_7yr'` in DB vs `'extended_7yr'` in Domain).
5. The `UserGoal` entity in domain requires persisting fields `id`, `source_text`, `language`, `intent`, and `status`. It is child data of `Case` and should enforce relational constraints like other child tables (`case_id` column, `FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE RESTRICT` for tombstone compatibility, compound primary key `(case_id, id)`, and an index `idx_user_goals_case`).
6. Because tests in `test_schema.py` assume the current schemas (e.g., lowercased CaseState values in `setUp`), aligning `schema.py` with domain enums will cause those tests to fail. Thus, corresponding updates to case inserts and assertions in `test_schema.py` are required.

## 3. Caveats
* We assumed that the domain enums defined in `value_objects.py` and `lifecycle.py` are the single source of truth and cannot be modified (as described in the prompt and `docs/DOMAIN_MODEL.md` as "frozen").
* No integration tests were run with active python domain objects loading from database because the concrete repository code is part of a subsequent milestone.

## 4. Conclusion
We have identified 14 distinct column mismatch categories between `packages/database/schema.py` and `packages/domain/`, designed the `user_goals` table, and detailed the necessary updates in `test_schema.py`. Implementing these changes will ensure that data validation at the database level matches validation at the domain level.

## 5. Verification Method
To verify the corrections once implemented:
1. Re-run `python3 -m unittest packages/database/tests/test_schema.py`.
2. Inspect `schema.py` to confirm that all proposed `CHECK` constraints match the exact domain enums.
3. Verify that the `user_goals` table is successfully created and has index `idx_user_goals_case` by running `sqlite3` commands or verifying via unittest suite.
