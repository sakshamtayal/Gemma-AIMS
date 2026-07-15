# Milestone 1: Enum & Child Schema Alignment Analysis

## Executive Summary
This report details the alignment between the SQLite database schema (`packages/database/schema.py`) and the domain model definitions (`packages/domain/value_objects.py` and `packages/domain/lifecycle.py`), identifying multiple constraint mismatches. In addition, it outlines the SQLite schema design for the `user_goals` table based on the `UserGoal` entity and details the necessary updates for the unit test suite (`packages/database/tests/test_schema.py`) to verify the corrected schema.

---

## 1. Mismatch Analysis: Database Constraints vs. Domain Enums

A comparison of SQLite `CHECK` constraints in `schema.py` and the corresponding Python domain enums/lifecycle definitions reveals 14 distinct column-level mismatches. Below is a detailed summary:

| Table | Column | Database Schema CHECK Constraint | Python Domain Enum / Lifecycle Statuses | Mismatches Identified | Corrected Database CHECK Constraint |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `cases` | `jurisdiction` | `'IN', 'IN-DL', 'IN-MH', 'IN-KA', 'IN-TN', 'IN-WB', 'IN-GJ', 'IN-UP', 'IN-RJ', 'IN-OTHER'` | `IN`, `IN-DL`, `IN-MH`, `IN-KA`, `IN-TN`, `IN-WB`, `IN-GJ`, `IN-UP`, `IN-RJ` | `'IN-OTHER'` is present in DB but not in domain `Jurisdiction` | `'IN', 'IN-DL', 'IN-MH', 'IN-KA', 'IN-TN', 'IN-WB', 'IN-GJ', 'IN-UP', 'IN-RJ'` |
| `cases` | `retention_state` | `'active', 'standard_3yr', 'standard_7yr', 'permanent'` | `standard_3yr`, `extended_7yr`, `permanent` | `'active'` in DB is not in domain; `'standard_7yr'` in DB is `'extended_7yr'` in domain | `'standard_3yr', 'extended_7yr', 'permanent'` |
| `cases` | `state` | `'open', 'intake', 'researching', 'planning', 'drafting', 'review', 'closed', 'escalated', 'archived'` | `Open`, `Intake`, `Researching`, `Planning`, `Drafting`, `Review`, `Closed`, `Archived`, `Escalated` | DB uses lowercase strings; Domain uses Title Case. This case difference causes runtime `CHECK` constraint failures as SQLite string matching is case-sensitive | `'Open', 'Intake', 'Researching', 'Planning', 'Drafting', 'Review', 'Closed', 'Escalated', 'Archived'` |
| `facts` | `sensitivity` | `'standard', 'sensitive', 'highly_sensitive'` | `standard`, `sensitive`, `restricted` | `'highly_sensitive'` in DB is `'restricted'` in domain `Sensitivity` | `'standard', 'sensitive', 'restricted'` |
| `evidence` | `access_scope` | `'case_private', 'case_shared', 'public'` | `case_private`, `legal_aid`, `public_record` | `'case_shared'` in DB is `'legal_aid'` in domain; `'public'` in DB is `'public_record'` in domain | `'case_private', 'legal_aid', 'public_record'` |
| `evidence` | `parser_state` | `'raw', 'parsing', 'parsed', 'quarantined', 'certified'` | `pending`, `parsed`, `quarantined` | DB has `'raw'`, `'parsing'`, `'certified'` (not in domain); Domain has `"pending"` (not in DB) | `'pending', 'parsed', 'quarantined'` |
| `drafts` | `verification_state` | `'pending', 'in_progress', 'verified', 'failed'` | `pending`, `passed`, `failed` | DB has `'in_progress'`, `'verified'` (not in domain); Domain has `"passed"` (not in DB) | `'pending', 'passed', 'failed'` |
| `drafts` | `approval_state` | `'draft', 'pending_review', 'approved', 'rejected'` | `draft`, `approved` | DB has `'pending_review'`, `'rejected'` (not in domain) | `'draft', 'approved'` |
| `legal_issues` | `jurisdiction` | `'IN', 'IN-DL', 'IN-MH', 'IN-KA', 'IN-TN', 'IN-WB', 'IN-GJ', 'IN-UP', 'IN-RJ', 'IN-OTHER'` | `IN`, `IN-DL`, `IN-MH`, `IN-KA', 'IN-TN`, `IN-WB`, `IN-GJ`, `IN-UP`, `IN-RJ` | `'IN-OTHER'` is present in DB but not in domain `Jurisdiction` | `'IN', 'IN-DL', 'IN-MH', 'IN-KA', 'IN-TN', 'IN-WB', 'IN-GJ', 'IN-UP', 'IN-RJ'` |
| `legal_issues` | `status` | `'open', 'analyzing', 'classified', 'resolved', 'escalated'` | `candidate`, `active`, `ruled_out` | Entirely mismatched. Domain uses `'candidate'`, `'active'`, `'ruled_out'` | `'candidate', 'active', 'ruled_out'` |
| `strategies` | `action_risk` | `'low', 'medium', 'high', 'critical'` | `routine`, `sensitive`, `high`, `emergency` | DB uses `'low'`, `'medium'`, `'critical'`; Domain uses `'routine'`, `'sensitive'`, `'emergency'` | `'routine', 'sensitive', 'high', 'emergency'` |
| `timeline_events` | `date_certainty` | `'certain', 'approximate', 'unknown'` | `certain`, `approximate`, `estimated` | `'unknown'` in DB is `'estimated'` in domain `DateCertainty` | `'certain', 'approximate', 'estimated'` |
| `trust_reports` | `risk` | `'low', 'medium', 'high', 'critical'` | `routine`, `sensitive`, `high`, `emergency` | DB uses `'low'`, `'medium'`, `'critical'`; Domain uses `'routine'`, `'sensitive'`, `'emergency'` | `'routine', 'sensitive', 'high', 'emergency'` |

---

## 2. Proposed SQLite Schema Corrections for `schema.py`

Below are the exact SQL replacements for the mismatched sections in `packages/database/schema.py`.

### 2.1 Table `cases`
Replace columns:
```sql
    jurisdiction     TEXT NOT NULL
                     CHECK (jurisdiction IN ('IN', 'IN-DL', 'IN-MH', 'IN-KA', 'IN-TN',
                                             'IN-WB', 'IN-GJ', 'IN-UP', 'IN-RJ')),
    language         TEXT NOT NULL,
    retention_state  TEXT NOT NULL
                     CHECK (retention_state IN ('standard_3yr', 'extended_7yr', 'permanent')),
    state            TEXT NOT NULL
                     CHECK (state IN ('Open', 'Intake', 'Researching', 'Planning',
                                      'Drafting', 'Review', 'Closed', 'Escalated', 'Archived')),
```

### 2.2 Table `facts`
Replace `sensitivity` column:
```sql
    sensitivity       TEXT NOT NULL
                      CHECK (sensitivity IN ('standard', 'sensitive', 'restricted')),
```

### 2.3 Table `evidence`
Replace `access_scope` and `parser_state` columns:
```sql
    access_scope     TEXT NOT NULL
                     CHECK (access_scope IN ('case_private', 'legal_aid', 'public_record')),
    parser_state     TEXT NOT NULL
                     CHECK (parser_state IN ('pending', 'parsed', 'quarantined')),
```

### 2.4 Table `drafts`
Replace `verification_state` and `approval_state` columns:
```sql
    verification_state   TEXT NOT NULL
                         CHECK (verification_state IN ('pending', 'passed', 'failed')),
    approval_state       TEXT NOT NULL
                         CHECK (approval_state IN ('draft', 'approved')),
```

### 2.5 Table `legal_issues`
Replace `jurisdiction` and `status` columns:
```sql
    jurisdiction                TEXT NOT NULL
                                CHECK (jurisdiction IN ('IN', 'IN-DL', 'IN-MH', 'IN-KA',
                                                        'IN-TN', 'IN-WB', 'IN-GJ', 'IN-UP',
                                                        'IN-RJ')),
    timeframe                   TEXT NOT NULL,
    status                      TEXT NOT NULL
                                CHECK (status IN ('candidate', 'active', 'ruled_out')),
```

### 2.6 Table `strategies`
Replace `action_risk` column:
```sql
    action_risk   TEXT NOT NULL
                  CHECK (action_risk IN ('routine', 'sensitive', 'high', 'emergency')),
```

### 2.7 Table `timeline_events`
Replace `date_certainty` column:
```sql
    date_certainty       TEXT NOT NULL
                         CHECK (date_certainty IN ('certain', 'approximate', 'estimated')),
```

### 2.8 Table `trust_reports`
Replace `risk` column:
```sql
    risk                TEXT NOT NULL
                        CHECK (risk IN ('routine', 'sensitive', 'high', 'emergency')),
```

---

## 3. SQLite Schema Design for `user_goals`

The `UserGoal` entity is defined as:
```python
@dataclass(frozen=True, eq=False)
class UserGoal:
    id: str
    source_text: str
    language: str
    intent: str
    status: UserGoalStatus  # "active", "completed", "cancelled"
```
It is a child of the `Case` aggregate. Following the system database guidelines and existing child schemas (such as `facts` and `evidence`), the `user_goals` table design incorporates `case_id`, optimistic-locking foreign-key patterns, and defensive `CHECK` constraints.

### 3.1 Table Definition
```sql
-- ---------------------------------------------------------------------------
-- 14. USER GOALS — child of Case
-- ---------------------------------------------------------------------------
CREATE TABLE user_goals (
    id           TEXT NOT NULL,
    case_id      TEXT NOT NULL,
    source_text  TEXT NOT NULL,
    language     TEXT NOT NULL,
    intent       TEXT NOT NULL,
    status       TEXT NOT NULL
                 CHECK (status IN ('active', 'completed', 'cancelled')),
    PRIMARY KEY (case_id, id),
    FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE RESTRICT
);

CREATE INDEX idx_user_goals_case ON user_goals(case_id);
```

### 3.2 Design Rationales
1. **Compound Primary Key**: `PRIMARY KEY (case_id, id)` co-locates the user goal data under its parent case boundary, matching patterns in other child entities.
2. **ON DELETE RESTRICT**: Ensures that cases with attached user goals cannot be deleted directly via raw SQL deletes, maintaining consistency with the aggregate tombstone delete architecture (`is_deleted=1`).
3. **Enum Validation**: Matches `UserGoalStatus` exactly using a SQLite `CHECK` constraint.
4. **Index Strategy**: `idx_user_goals_case` optimizes query retrieval when reloading the full `Case` aggregate structure.

---

## 4. Test Updates Required in `test_schema.py`

To verify the schema alignment and additions, the unit test suite (`packages/database/tests/test_schema.py`) must be updated in three categories:

### 4.1 Update Structural Verification
* **Table List**: Add `"user_goals"` to `TestTableExistence.ALL_TABLES`.
  ```python
  ALL_TABLES = {
      "schema_version",
      "cases", "facts", "evidence", "drafts", "delegation_grants",
      "domain_events", "audit_events",
      "legal_issues", "applicable_laws", "citations",
      "strategies", "timeline_events", "trust_reports", "user_goals",
  }
  ```
* **Index List**: Add `"idx_user_goals_case"` to `TestIndexes.REQUIRED_INDEXES`.
  ```python
  REQUIRED_INDEXES = {
      ...
      "idx_trust_reports_case",
      "idx_user_goals_case",
  }
  ```

### 4.2 Case Title Case Setup Updates
Since the database now enforces the domain `CaseState` values (`'Open'`, `'Intake'`, etc.), all `setUp` methods and queries that insert cases must be updated to use `'Open'` (Title Case) instead of `'open'` (lowercase) to avoid raising `sqlite3.IntegrityError` during test setups:
* Modify the case state list in `TestCasesTable.test_cases_accepts_all_valid_states`:
  ```python
  valid_states = ['Open', 'Intake', 'Researching', 'Planning', 'Drafting', 'Review', 'Closed', 'Escalated', 'Archived']
  ```
* In every class `setUp()` method where a case insert takes place (e.g. `TestFactsTable`, `TestEvidenceTable`, `TestDraftsTable`, `TestDomainEventsTable`, `TestDelegationGrantsTable`, `TestForeignKeyEnforcement`, `TestStrategiesTable`, `TestTimelineEventsTable`, `TestTrustReportsTable`, `TestLegalIssuesTable`, `TestCitationsTable`), change the `'open'` state value to `'Open'`:
  ```python
  self.conn.execute(
      "INSERT INTO cases (id, owner, jurisdiction, language, "
      "retention_state, state, created_at, updated_at) "
      "VALUES ('c1', 'user', 'IN-DL', 'en', 'standard_3yr', "
      "'Open', '2026-07-15', '2026-07-15')"
  )
  ```

### 4.3 Add New Verification Tests
Add a test class to test the `user_goals` schema, status validations, and foreign key boundaries:
```python
class TestUserGoalsTable(unittest.TestCase):
    """Verify columns, CHECK enums, and foreign key relationships on user_goals."""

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

    def test_user_goals_table_has_all_columns(self):
        cursor = self.conn.execute("PRAGMA table_info(user_goals)")
        columns = {row[1] for row in cursor.fetchall()}
        expected = {"id", "case_id", "source_text", "language", "intent", "status"}
        self.assertEqual(columns, expected)

    def test_user_goals_rejects_invalid_status(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO user_goals (id, case_id, source_text, language, intent, status) "
                "VALUES ('g1', 'c1', 'Get refund', 'en', 'claim_refund', 'invalid_status')"
            )

    def test_user_goals_accepts_all_valid_statuses(self):
        valid_statuses = ['active', 'completed', 'cancelled']
        for i, status in enumerate(valid_statuses):
            self.conn.execute(
                "INSERT INTO user_goals (id, case_id, source_text, language, intent, status) "
                "VALUES (?, 'c1', 'text', 'en', 'intent', ?)",
                (f"g-{i}", status)
            )

    def test_delete_case_blocked_by_user_goal(self):
        self.conn.execute(
            "INSERT INTO user_goals (id, case_id, source_text, language, intent, status) "
            "VALUES ('g1', 'c1', 'text', 'en', 'intent', 'active')"
        )
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("DELETE FROM cases WHERE id='c1'")
```

### 4.4 Update Enum Checks for Corrected Columns
Update existing tests to reflect domain enum changes:
* In `TestStrategiesTable.test_strategies_accepts_all_valid_risk_levels`:
  Update `['low', 'medium', 'high', 'critical']` to `['routine', 'sensitive', 'high', 'emergency']`.
* Add explicit checks to verify corrected CHECK constraints (e.g. testing that `retention_state` rejects `'active'` and `'standard_7yr'` but accepts `'extended_7yr'`).
