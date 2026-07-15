# Milestone 1 Analysis: Enum & Child Schema Alignment

## Executive Summary
This analysis investigates alignment issues between Python domain enums (defined in `packages/domain/value_objects.py` and `packages/domain/lifecycle.py`) and the SQLite CHECK constraints (defined in `packages/database/schema.py`). 

A total of **13 mismatches** (including casing issues, missing/extra enum values, and outdated statuses) were found across 10 tables. Additionally, we provide the SQLite schema design for the missing `user_goals` child table (per the `UserGoal` entity in `entities.py`) and outline the updates required in the test suite `packages/database/tests/test_schema.py` to ensure validation.

---

## 1. Domain Enums vs. Database CHECK Constraint Mismatches

| Table | Column | SQLite CHECK Constraint (Current) | Python Domain Enum Class & Values | Mismatch Description |
|---|---|---|---|---|
| `cases` | `jurisdiction` | `'IN', 'IN-DL', 'IN-MH', 'IN-KA', 'IN-TN', 'IN-WB', 'IN-GJ', 'IN-UP', 'IN-RJ', 'IN-OTHER'` | `Jurisdiction`:<br>`'IN', 'IN-DL', 'IN-MH', 'IN-KA', 'IN-TN', 'IN-WB', 'IN-GJ', 'IN-UP', 'IN-RJ'` | SQLite includes `'IN-OTHER'` which is not defined in the domain enum. |
| `cases` | `retention_state` | `'active', 'standard_3yr', 'standard_7yr', 'permanent'` | `RetentionState`:<br>`'standard_3yr', 'extended_7yr', 'permanent'` | SQLite includes `'active'` (not in domain) and uses `'standard_7yr'` instead of domain's `'extended_7yr'`. |
| `cases` | `state` | `'open', 'intake', 'researching', 'planning', 'drafting', 'review', 'closed', 'escalated', 'archived'` | `CaseState`:<br>`'Open', 'Intake', 'Researching', 'Planning', 'Drafting', 'Review', 'Closed', 'Archived', 'Escalated'` | **Casing Mismatch**: Domain uses Title Case, whereas SQLite CHECK constraint enforces lowercase values. |
| `facts` | `sensitivity` | `'standard', 'sensitive', 'highly_sensitive'` | `Sensitivity`:<br>`'standard', 'sensitive', 'restricted'` | SQLite includes `'highly_sensitive'` which does not exist; Python domain uses `'restricted'` instead. |
| `evidence` | `access_scope` | `'case_private', 'case_shared', 'public'` | `AccessScope`:<br>`'case_private', 'legal_aid', 'public_record'` | SQLite contains `'case_shared'` and `'public'` (outdated); domain uses `'legal_aid'` and `'public_record'`. |
| `evidence` | `parser_state` | `'raw', 'parsing', 'parsed', 'quarantined', 'certified'` | `EvidenceParserState`:<br>`'pending', 'parsed', 'quarantined'` | SQLite contains obsolete workflow states (`'raw'`, `'parsing'`, `'certified'`); domain uses `'pending'` instead of `'raw'`. |
| `drafts` | `verification_state` | `'pending', 'in_progress', 'verified', 'failed'` | `VerificationState`:<br>`'pending', 'passed', 'failed'` | SQLite has `'in_progress'` and `'verified'`; domain uses `'passed'` to indicate successful verification. |
| `drafts` | `approval_state` | `'draft', 'pending_review', 'approved', 'rejected'` | `ApprovalState`:<br>`'draft', 'approved'` | SQLite includes intermediate/terminal states `'pending_review'` and `'rejected'` not defined in domain enum. |
| `legal_issues` | `jurisdiction` | Same as `cases.jurisdiction` | Same as `cases.jurisdiction` | SQLite includes `'IN-OTHER'` which is not in the domain enum. |
| `legal_issues` | `status` | `'open', 'analyzing', 'classified', 'resolved', 'escalated'` | `LegalIssueStatus`:<br>`'candidate', 'active', 'ruled_out'` | **Complete Mismatch**: Database uses legacy flow states; domain uses `'candidate'`, `'active'`, `'ruled_out'`. |
| `strategies` | `action_risk` | `'low', 'medium', 'high', 'critical'` | `RiskLevel`:<br>`'routine', 'sensitive', 'high', 'emergency'` | SQLite uses risk descriptors `'low'`, `'medium'`, `'critical'`; domain uses `'routine'`, `'sensitive'`, `'emergency'`. |
| `timeline_events` | `date_certainty` | `'certain', 'approximate', 'unknown'` | `DateCertainty`:<br>`'certain', 'approximate', 'estimated'` | SQLite includes `'unknown'`; domain uses `'estimated'` instead. |
| `trust_reports` | `risk` | `'low', 'medium', 'high', 'critical'` | `RiskLevel`:<br>`'routine', 'sensitive', 'high', 'emergency'` | Same risk descriptor mismatch as in `strategies.action_risk`. |

---

## 2. Exact Proposed Corrections for `schema.py`

To align `packages/database/schema.py` with the domain models, replace the corresponding SQL blocks inside `SCHEMA_SQL` as proposed below:

### Cases Table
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

-- Proposed Correction:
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

### Facts Table
```sql
-- Before:
    sensitivity       TEXT NOT NULL
                      CHECK (sensitivity IN ('standard', 'sensitive', 'highly_sensitive')),

-- Proposed Correction:
    sensitivity       TEXT NOT NULL
                      CHECK (sensitivity IN ('standard', 'sensitive', 'restricted')),
```

### Evidence Table
```sql
-- Before:
    access_scope     TEXT NOT NULL
                     CHECK (access_scope IN ('case_private', 'case_shared', 'public')),
    parser_state     TEXT NOT NULL
                     CHECK (parser_state IN ('raw', 'parsing', 'parsed', 'quarantined', 'certified')),

-- Proposed Correction:
    access_scope     TEXT NOT NULL
                     CHECK (access_scope IN ('case_private', 'legal_aid', 'public_record')),
    parser_state     TEXT NOT NULL
                     CHECK (parser_state IN ('pending', 'parsed', 'quarantined')),
```

### Drafts Table
```sql
-- Before:
    verification_state   TEXT NOT NULL
                         CHECK (verification_state IN ('pending', 'in_progress',
                                                        'verified', 'failed')),
    approval_state       TEXT NOT NULL
                         CHECK (approval_state IN ('draft', 'pending_review',
                                                   'approved', 'rejected')),

-- Proposed Correction:
    verification_state   TEXT NOT NULL
                         CHECK (verification_state IN ('pending', 'passed', 'failed')),
    approval_state       TEXT NOT NULL
                         CHECK (approval_state IN ('draft', 'approved')),
```

### Legal Issues Table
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

-- Proposed Correction:
    jurisdiction                TEXT NOT NULL
                                CHECK (jurisdiction IN ('IN', 'IN-DL', 'IN-MH', 'IN-KA',
                                                        'IN-TN', 'IN-WB', 'IN-GJ', 'IN-UP',
                                                        'IN-RJ')),
    timeframe                   TEXT NOT NULL,
    status                      TEXT NOT NULL
                                CHECK (status IN ('candidate', 'active', 'ruled_out')),
```

### Strategies Table
```sql
-- Before:
    action_risk   TEXT NOT NULL
                  CHECK (action_risk IN ('low', 'medium', 'high', 'critical')),

-- Proposed Correction:
    action_risk   TEXT NOT NULL
                  CHECK (action_risk IN ('routine', 'sensitive', 'high', 'emergency')),
```

### Timeline Events Table
```sql
-- Before:
    date_certainty       TEXT NOT NULL
                         CHECK (date_certainty IN ('certain', 'approximate', 'unknown')),

-- Proposed Correction:
    date_certainty       TEXT NOT NULL
                         CHECK (date_certainty IN ('certain', 'approximate', 'estimated')),
```

### Trust Reports Table
```sql
-- Before:
    risk                TEXT NOT NULL
                        CHECK (risk IN ('low', 'medium', 'high', 'critical')),

-- Proposed Correction:
    risk                TEXT NOT NULL
                        CHECK (risk IN ('routine', 'sensitive', 'high', 'emergency')),
```

---

## 3. SQLite Table Schema Design for `user_goals`

Based on the `UserGoal` domain entity (containing `id`, `source_text`, `language`, `intent`, and `status: UserGoalStatus`) and its containment inside the `Case` aggregate root, we design the `user_goals` table as follows:

```sql
-- ---------------------------------------------------------------------------
-- 14. USER GOALS — citizen-stated desired outcomes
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

### Structural Design Rationale
- **Composite Primary Key (`case_id`, `id`)**: Direct child model relationship ensuring containment within a parent Case.
- **`ON DELETE RESTRICT`**: Adheres to the offline-first tombstone model where direct SQLite `DELETE` on a parent case is prevented if child goals exist.
- **CHECK Constraint for Status**: Aligns directly with `UserGoalStatus` values (`active`, `completed`, `cancelled`).
- **Foreign Key**: Enforces referential integrity pointing to `cases(id)`.
- **Index (`idx_user_goals_case`)**: Optimizes common retrieval patterns fetching all user goals for a specific case aggregate.

---

## 4. Test Updates Required in `test_schema.py`

To verify the schema updates and the new `user_goals` table, the following updates are required in `packages/database/tests/test_schema.py`:

### Update 1: Add `user_goals` to existence check
In `TestTableExistence.ALL_TABLES`, add `"user_goals"` to the set:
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

### Update 2: Update Case Status Acceptance Tests
In `TestCasesTable.test_cases_accepts_all_valid_states`, update the `valid_states` list to match the new Title Case values:
```python
    def test_cases_accepts_all_valid_states(self):
        valid_states = ['Open', 'Intake', 'Researching', 'Planning',
                        'Drafting', 'Review', 'Closed', 'Escalated', 'Archived']
        for i, state in enumerate(valid_states):
            self.conn.execute(
                "INSERT INTO cases (id, owner, jurisdiction, language, "
                "retention_state, state, created_at, updated_at) "
                "VALUES (?, 'user', 'IN-DL', 'en', 'standard_3yr', ?, "
                "'2026-07-15', '2026-07-15')",
                (f"c-{i}", state)
            )
```

### Update 3: Update Strategies Valid Risk Levels
In `TestStrategiesTable.test_strategies_accepts_all_valid_risk_levels`, update valid risk levels to match `RiskLevel` enum values:
```python
    def test_strategies_accepts_all_valid_risk_levels(self):
        for risk in ['routine', 'sensitive', 'high', 'emergency']:
            with self.subTest(risk=risk):
                self.conn.execute(
                    "INSERT INTO strategies (id, case_id, assumptions, dependencies, "
                    "action_risk) "
                    "VALUES (?, 'c1', '[]', '[]', ?)",
                    (f"s-{risk}", risk)
                )
```

### Update 4: Add `idx_user_goals_case` to Index Verification
In `TestIndexes.REQUIRED_INDEXES`, add `"idx_user_goals_case"`:
```python
    REQUIRED_INDEXES = {
        # ... existing ...
        "idx_trust_reports_case",
        "idx_user_goals_case",  # Added
    }
```

### Update 5: Add `TestUserGoalsTable` Class
Add a new unit test class to assert the correctness and constraints of the `user_goals` table:
```python
class TestUserGoalsTable(unittest.TestCase):
    """Verify user_goals columns, foreign keys, and CHECK status constraints."""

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
                "VALUES ('g1', 'c1', 'Get refund', 'en', 'refund', 'invalid_status')"
            )

    def test_user_goals_accepts_valid_statuses(self):
        for status in ['active', 'completed', 'cancelled']:
            self.conn.execute(
                "INSERT INTO user_goals (id, case_id, source_text, language, intent, status) "
                "VALUES (?, 'c1', 'Text', 'en', 'intent', ?)",
                (f"g-{status}", status)
            )

    def test_user_goals_requires_valid_case(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO user_goals (id, case_id, source_text, language, intent, status) "
                "VALUES ('g1', 'nonexistent', 'Text', 'en', 'intent', 'active')"
            )
```

### Update 6: Add delete case check for user goals
Under `TestForeignKeyEnforcement`, add a test to verify ON DELETE RESTRICT behaviour for user goals:
```python
    def test_delete_case_blocked_by_user_goal(self):
        """ON DELETE RESTRICT: cannot DELETE case that has user goals."""
        self.conn.execute(
            "INSERT INTO user_goals (id, case_id, source_text, language, intent, status) "
            "VALUES ('g1', 'c1', 'Text', 'en', 'intent', 'active')"
        )
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("DELETE FROM cases WHERE id='c1'")
```
