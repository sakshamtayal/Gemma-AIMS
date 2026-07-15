# Analysis: Milestone 1 — Enum & Child Schema Alignment

This document outlines the investigation, identified mismatches, proposed corrections, and design decisions for aligning the SQLite database schema with the NyayaBot frozen domain models.

---

## 1. Executive Summary

Milestone 1 focuses on two primary objectives:
1. **Enum Alignment**: Ensuring that SQLite `CHECK` constraints on all columns representing domain enums precisely match the actual values defined in `packages/domain/value_objects.py` and `packages/domain/lifecycle.py`.
2. **Child Schema Addition**: Designing and documenting the SQLite table schema for `user_goals` based on the domain `UserGoal` entity in `packages/domain/entities.py` (which maps to child alignment requirements).

Our investigation identified **11 enums with critical mismatches** between the domain and database layers. The database contains obsolete values (e.g. `IN-OTHER`, `low`/`medium`, `case_shared`) and incorrect casing (`open` instead of `Open`), which will lead to runtime failures or data integrity violations when domain objects are serialized and persisted.

---

## 2. Enum & CHECK Constraint Comparison

The table below contrasts the domain enums defined in `packages/domain/` with the current SQLite schema definitions in `packages/database/schema.py`.

| Enum Class (Domain Location) | Database Table & Column | Domain Values (Python) | DB CHECK Values (SQL) | Status / Action Needed |
| :--- | :--- | :--- | :--- | :--- |
| **Jurisdiction** (`value_objects.py`) | `cases.jurisdiction`, `legal_issues.jurisdiction` | `'IN'`, `'IN-DL'`, `'IN-MH'`, `'IN-KA'`, `'IN-TN'`, `'IN-WB'`, `'IN-GJ'`, `'IN-UP'`, `'IN-RJ'` | `'IN'`, `'IN-DL'`, `'IN-MH'`, `'IN-KA'`, `'IN-TN'`, `'IN-WB'`, `'IN-GJ'`, `'IN-UP'`, `'IN-RJ'`, `'IN-OTHER'` | **Mismatch**: Remove `'IN-OTHER'` from the database schema CHECK constraint. |
| **RetentionState** (`value_objects.py`) | `cases.retention_state` | `'standard_3yr'`, `'extended_7yr'`, `'permanent'` | `'active'`, `'standard_3yr'`, `'standard_7yr'`, `'permanent'` | **Mismatch**: Remove `'active'`, correct `'standard_7yr'` to `'extended_7yr'`. |
| **CaseState** (`lifecycle.py`) | `cases.state` | `'Open'`, `'Intake'`, `'Researching'`, `'Planning'`, `'Drafting'`, `'Review'`, `'Closed'`, `'Archived'`, `'Escalated'` | `'open'`, `'intake'`, `'researching'`, `'planning'`, `'drafting'`, `'review'`, `'closed'`, `'escalated'`, `'archived'` | **Mismatch**: Case mismatch. Domain uses TitleCase, DB uses lowercase. Update DB to TitleCase. |
| **Sensitivity** (`value_objects.py`) | `facts.sensitivity` | `'standard'`, `'sensitive'`, `'restricted'` | `'standard'`, `'sensitive'`, `'highly_sensitive'` | **Mismatch**: Remove `'highly_sensitive'`, add `'restricted'`. |
| **AccessScope** (`value_objects.py`) | `evidence.access_scope` | `'case_private'`, `'legal_aid'`, `'public_record'` | `'case_private'`, `'case_shared'`, `'public'` | **Mismatch**: Remove `'case_shared'`, `'public'`, add `'legal_aid'`, `'public_record'`. |
| **EvidenceParserState** (`value_objects.py`) | `evidence.parser_state` | `'pending'`, `'parsed'`, `'quarantined'` | `'raw'`, `'parsing'`, `'parsed'`, `'quarantined'`, `'certified'` | **Mismatch**: Remove `'raw'`, `'parsing'`, `'certified'`, add `'pending'`. |
| **VerificationState** (`value_objects.py`) | `drafts.verification_state` | `'pending'`, `'passed'`, `'failed'` | `'pending'`, `'in_progress'`, `'verified'`, `'failed'` | **Mismatch**: Remove `'in_progress'`, `'verified'`, add `'passed'`. |
| **ApprovalState** (`value_objects.py`) | `drafts.approval_state` | `'draft'`, `'approved'` | `'draft'`, `'pending_review'`, `'approved'`, `'rejected'` | **Mismatch**: Remove `'pending_review'`, `'rejected'`. |
| **LegalIssueStatus** (`value_objects.py`) | `legal_issues.status` | `'candidate'`, `'active'`, `'ruled_out'` | `'open'`, `'analyzing'`, `'classified'`, `'resolved'`, `'escalated'` | **Mismatch**: Completely align status values with domain: `'candidate'`, `'active'`, `'ruled_out'`. |
| **RiskLevel** (`value_objects.py`) | `strategies.action_risk`, `trust_reports.risk` | `'routine'`, `'sensitive'`, `'high'`, `'emergency'` | `'low'`, `'medium'`, `'high'`, `'critical'` | **Mismatch**: Completely align with domain: `'routine'`, `'sensitive'`, `'high'`, `'emergency'`. |
| **DateCertainty** (`value_objects.py`) | `timeline_events.date_certainty` | `'certain'`, `'approximate'`, `'estimated'` | `'certain'`, `'approximate'`, `'unknown'` | **Mismatch**: Remove `'unknown'`, add `'estimated'`. |
| **CitationVerificationResult** (`value_objects.py`) | `citations.verification_result` | `'verified'`, `'unverified'`, `'disputed'` | `'verified'`, `'unverified'`, `'disputed'` | **Aligned**: No changes required. |

---

## 3. Proposed Corrections for `packages/database/schema.py`

To fix all the discrepancies, the following modifications are proposed for the `SCHEMA_SQL` definition in `packages/database/schema.py`.

### 3.1 `cases` table
```sql
-- Before:
    jurisdiction     TEXT NOT NULL
                     CHECK (jurisdiction IN ('IN', 'IN-DL', 'IN-MH', 'IN-KA', 'IN-TN',
                                             'IN-WB', 'IN-GJ', 'IN-UP', 'IN-RJ', 'IN-OTHER')),
    language         TEXT NOT NULL,
    retention_state  TEXT NOT NULL
                     CHECK (retention_state IN ('active', 'standard_3yr', 'standard_7yr', 'permanent')),
    state            TEXT NOT NULL
                     CHECK (state IN ('open', 'intake', 'researching', 'planning',
                                      'drafting', 'review', 'closed', 'escalated', 'archived')),

-- After:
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

### 3.2 `facts` table
```sql
-- Before:
    sensitivity       TEXT NOT NULL
                      CHECK (sensitivity IN ('standard', 'sensitive', 'highly_sensitive')),

-- After:
    sensitivity       TEXT NOT NULL
                      CHECK (sensitivity IN ('standard', 'sensitive', 'restricted')),
```

### 3.3 `evidence` table
```sql
-- Before:
    access_scope     TEXT NOT NULL
                     CHECK (access_scope IN ('case_private', 'case_shared', 'public')),
    parser_state     TEXT NOT NULL
                     CHECK (parser_state IN ('raw', 'parsing', 'parsed', 'quarantined', 'certified')),

-- After:
    access_scope     TEXT NOT NULL
                     CHECK (access_scope IN ('case_private', 'legal_aid', 'public_record')),
    parser_state     TEXT NOT NULL
                     CHECK (parser_state IN ('pending', 'parsed', 'quarantined')),
```

### 3.4 `drafts` table
```sql
-- Before:
    verification_state   TEXT NOT NULL
                         CHECK (verification_state IN ('pending', 'in_progress',
                                                        'verified', 'failed')),
    approval_state       TEXT NOT NULL
                         CHECK (approval_state IN ('draft', 'pending_review',
                                                   'approved', 'rejected')),

-- After:
    verification_state   TEXT NOT NULL
                         CHECK (verification_state IN ('pending', 'passed', 'failed')),
    approval_state       TEXT NOT NULL
                         CHECK (approval_state IN ('draft', 'approved')),
```

### 3.5 `legal_issues` table
```sql
-- Before:
    jurisdiction                TEXT NOT NULL
                                CHECK (jurisdiction IN ('IN', 'IN-DL', 'IN-MH', 'IN-KA',
                                                        'IN-TN', 'IN-WB', 'IN-GJ', 'IN-UP',
                                                        'IN-RJ', 'IN-OTHER')),
    timeframe                   TEXT NOT NULL,
    status                      TEXT NOT NULL
                                CHECK (status IN ('open', 'analyzing', 'classified',
                                                  'resolved', 'escalated')),

-- After:
    jurisdiction                TEXT NOT NULL
                                CHECK (jurisdiction IN ('IN', 'IN-DL', 'IN-MH', 'IN-KA',
                                                        'IN-TN', 'IN-WB', 'IN-GJ', 'IN-UP',
                                                        'IN-RJ')),
    timeframe                   TEXT NOT NULL,
    status                      TEXT NOT NULL
                                CHECK (status IN ('candidate', 'active', 'ruled_out')),
```

### 3.6 `strategies` table
```sql
-- Before:
    action_risk   TEXT NOT NULL
                  CHECK (action_risk IN ('low', 'medium', 'high', 'critical')),

-- After:
    action_risk   TEXT NOT NULL
                  CHECK (action_risk IN ('routine', 'sensitive', 'high', 'emergency')),
```

### 3.7 `timeline_events` table
```sql
-- Before:
    date_certainty       TEXT NOT NULL
                         CHECK (date_certainty IN ('certain', 'approximate', 'unknown')),

-- After:
    date_certainty       TEXT NOT NULL
                         CHECK (date_certainty IN ('certain', 'approximate', 'estimated')),
```

### 3.8 `trust_reports` table
```sql
-- Before:
    risk                TEXT NOT NULL
                        CHECK (risk IN ('low', 'medium', 'high', 'critical')),

-- After:
    risk                TEXT NOT NULL
                        CHECK (risk IN ('routine', 'sensitive', 'high', 'emergency')),
```

---

## 4. SQLite Schema Design for `user_goals` Table

Based on the `UserGoal` domain entity dataclass in `packages/domain/entities.py`, the schema design incorporates a composite primary key structure and foreign key constraint ensuring child references are protected (`ON DELETE RESTRICT`).

```python
# From packages/domain/entities.py
@dataclass(frozen=True, eq=False)
class UserGoal:
    id: str
    source_text: str
    language: str
    intent: str
    status: UserGoalStatus
```

### 4.1 SQL Schema Declaration
Add this table to `SCHEMA_SQL` in `packages/database/schema.py` below `-- 13. TRUST REPORTS`:

```sql
-- ---------------------------------------------------------------------------
-- 14. USER GOALS — desired outcomes stated by the citizen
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

---

## 5. Required Test Updates in `packages/database/tests/test_schema.py`

Several existing tests must be modified to prevent them from failing when the schema enums are aligned. New tests must also be added for the `user_goals` table.

### 5.1 Updates to Table Existence Test
Update `TestTableExistence.ALL_TABLES` (line 40) to include `"user_goals"`:
```python
    ALL_TABLES = {
        "schema_version",
        "cases", "facts", "evidence", "drafts", "delegation_grants",
        "domain_events", "audit_events",
        "legal_issues", "applicable_laws", "citations",
        "strategies", "timeline_events", "trust_reports",
        "user_goals",  # Added
    }
```

### 5.2 Updates to Index Coverage Test
Update `TestIndexes.REQUIRED_INDEXES` (line 420) to include `"idx_user_goals_case"`:
```python
    REQUIRED_INDEXES = {
        # ... other indexes ...
        "idx_trust_reports_case",
        "idx_user_goals_case",  # Added
    }
```

### 5.3 Modifying Casing and Values in Existing Setup/Tests
Replace all occurrences of CaseState `'open'` in test database inserts with the TitleCase version `'Open'`. This includes:
- `TestCasesTable.test_cases_rejects_invalid_state` (fallback state value)
- `TestCasesTable.test_cases_rejects_invalid_jurisdiction` (fallback state value)
- `TestCasesTable.test_cases_rejects_invalid_retention_state` (fallback state value)
- `TestCasesTable.test_cases_accepts_all_valid_states`:
  ```python
  # Before:
  valid_states = ['open', 'intake', 'researching', 'planning',
                  'drafting', 'review', 'closed', 'escalated', 'archived']
  # After:
  valid_states = ['Open', 'Intake', 'Researching', 'Planning',
                  'Drafting', 'Review', 'Closed', 'Escalated', 'Archived']
  ```
- `TestFactsTable.setUp`
- `TestEvidenceTable.setUp`
- `TestDraftsTable.setUp`
- `TestDomainEventsTable.setUp`
- `TestDelegationGrantsTable.setUp`
- `TestForeignKeyEnforcement.setUp`
- `TestStrategiesTable.setUp`
- `TestTimelineEventsTable.setUp`
- `TestTrustReportsTable.setUp`
- `TestLegalIssuesTable.setUp`
- `TestCitationsTable.setUp`

### 5.4 Update Valid Risk Levels in `TestStrategiesTable`
In `test_strategies_accepts_all_valid_risk_levels`:
```python
# Before:
for risk in ['low', 'medium', 'high', 'critical']:
# After:
for risk in ['routine', 'sensitive', 'high', 'emergency']:
```

### 5.5 Add New Test Class for `user_goals`
Add the following test class to `packages/database/tests/test_schema.py`:
```python
class TestUserGoalsTable(unittest.TestCase):
    """Task 2: User goals table columns and CHECK constraints."""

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
                "VALUES ('g1', 'c1', 'source text', 'en', 'intent text', 'invalid_status')"
            )

    def test_user_goals_accepts_all_valid_statuses(self):
        for status in ['active', 'completed', 'cancelled']:
            self.conn.execute(
                "INSERT INTO user_goals (id, case_id, source_text, language, intent, status) "
                "VALUES (?, 'c1', 'source text', 'en', 'intent text', ?)",
                (f"g-{status}", status)
            )
```

---
*End of Analysis Report.*
