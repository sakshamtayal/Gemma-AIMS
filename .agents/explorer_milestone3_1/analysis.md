# Milestone 3 Analysis: Fact Lineage & Test Pass

This analysis outlines the database schema design and test changes required to implement **Milestone 3: Fact Lineage & Test Pass** for the NyayaBot database layer. Specifically, it addresses requirement **R6** to replace the direct self-referential column `superseded_by_id` in the `facts` table with a dedicated `fact_corrections` table, maintaining full support for lineage tracking without violating normalization and query isolation requirements.

---

## 1. Architectural Rationale & Design Decisions

### The Problem with Self-Referential Columns in Aggregate Children
In the prior schema, the `facts` table tracked correction lineage via `superseded_by_id`, which referenced another row in the `facts` table. This approach introduced several limitations:
1. **Coupling within Immutable Stream**: Facts in the domain model are versioned and logically immutable child projections. Modifying a column (`superseded_by_id`) on an existing fact record violates the immutable nature of fact history.
2. **Cross-Case Lineage Leakage**: Under the self-referential foreign key constraint `FOREIGN KEY (case_id, superseded_by_id) REFERENCES facts(case_id, id)`, the database must enforce that both facts belong to the same case. While this is valid, it complicates query paths and schema validation.
3. **M-to-N Correction Scenarios**: If multiple facts are consolidated into a single corrected fact, or if a single fact is split into multiple corrected facts, a single nullable `superseded_by_id` column cannot cleanly model the lineage.

### Dedicated Corrections Lineage Table (`fact_corrections`)
To address these issues, we design a dedicated `fact_corrections` table. This separates the entity state of a fact from its relational lineage.

#### Schema Definition for `fact_corrections`:
```sql
CREATE TABLE fact_corrections (
    case_id            TEXT NOT NULL,
    fact_id            TEXT NOT NULL,
    corrected_fact_id  TEXT NOT NULL,
    created_at         TEXT NOT NULL,
    PRIMARY KEY (case_id, fact_id, corrected_fact_id),
    FOREIGN KEY (case_id, fact_id) REFERENCES facts(case_id, id) ON DELETE RESTRICT,
    FOREIGN KEY (case_id, corrected_fact_id) REFERENCES facts(case_id, id) ON DELETE RESTRICT,
    CHECK (fact_id != corrected_fact_id)
);
```

#### Key Design Safeguards:
1. **Strict Context Isolation (Single-Case Boundary)**: By reusing `case_id` for both foreign keys (`FOREIGN KEY (case_id, fact_id)` and `FOREIGN KEY (case_id, corrected_fact_id)`), we ensure that a fact cannot be linked to a correction record unless both facts belong to the exact same case. This prevents cross-case lineage corruption at the database constraint level.
2. **Self-Correction Guard**: The check constraint `CHECK (fact_id != corrected_fact_id)` structurally blocks a fact from correcting itself.
3. **No Cascading Deletes**: `ON DELETE RESTRICT` prevents referenced facts from being deleted while a correction relationship exists, protecting the integrity of the lineage trail.
4. **Append-Only Compatibility**: A separate table allows correction records to be written as append-only records without modifying any columns in existing `facts` rows.

---

## 2. Proposed Changes to `packages/database/schema.py`

### 2.1 Refactored `facts` Table Schema
We remove the `superseded_by_id` column and its associated self-referential foreign key.

```python
# Before (packages/database/schema.py:55-73)
CREATE TABLE facts (
    id                TEXT NOT NULL,
    case_id           TEXT NOT NULL,
    value             TEXT NOT NULL,
    sensitivity       TEXT NOT NULL
                      CHECK (sensitivity IN ('standard', 'sensitive', 'restricted')),
    provenance        TEXT NOT NULL
                      CHECK (json_valid(provenance)),
    status            TEXT NOT NULL
                      CHECK (status IN ('unknown', 'proposed', 'confirmed',
                                        'corrected', 'contested', 'deleted')),
    confidence        REAL NOT NULL
                      CHECK (confidence >= 0.0 AND confidence <= 1.0),
    superseded_by_id  TEXT,
    created_at        TEXT NOT NULL,
    PRIMARY KEY (case_id, id),
    FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE RESTRICT,
    FOREIGN KEY (case_id, superseded_by_id) REFERENCES facts(case_id, id)
);

# After (Proposed changes)
CREATE TABLE facts (
    id                TEXT NOT NULL,
    case_id           TEXT NOT NULL,
    value             TEXT NOT NULL,
    sensitivity       TEXT NOT NULL
                      CHECK (sensitivity IN ('standard', 'sensitive', 'restricted')),
    provenance        TEXT NOT NULL
                      CHECK (json_valid(provenance)),
    status            TEXT NOT NULL
                      CHECK (status IN ('unknown', 'proposed', 'confirmed',
                                        'corrected', 'contested', 'deleted')),
    confidence        REAL NOT NULL
                      CHECK (confidence >= 0.0 AND confidence <= 1.0),
    created_at        TEXT NOT NULL,
    PRIMARY KEY (case_id, id),
    FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE RESTRICT
);
```

### 2.2 Adding `fact_corrections` Schema & Index
We append the new table and index directly after the `facts` table (before the `evidence` table block) to preserve foreign-key dependency order.

```sql
-- ---------------------------------------------------------------------------
-- 2b. FACT CORRECTIONS — fact corrections lineage (R6)
-- ---------------------------------------------------------------------------
CREATE TABLE fact_corrections (
    case_id            TEXT NOT NULL,
    fact_id            TEXT NOT NULL,
    corrected_fact_id  TEXT NOT NULL,
    created_at         TEXT NOT NULL,
    PRIMARY KEY (case_id, fact_id, corrected_fact_id),
    FOREIGN KEY (case_id, fact_id) REFERENCES facts(case_id, id) ON DELETE RESTRICT,
    FOREIGN KEY (case_id, corrected_fact_id) REFERENCES facts(case_id, id) ON DELETE RESTRICT,
    CHECK (fact_id != corrected_fact_id)
);

CREATE INDEX idx_fact_corrections_case ON fact_corrections(case_id);
```

---

## 3. Proposed Changes to `packages/database/tests/test_schema.py`

### 3.1 `TestTableExistence.ALL_TABLES` Update
We add `"fact_corrections"` to the set of expected tables.

```python
# Before (packages/database/tests/test_schema.py:40-47)
    ALL_TABLES = {
        "schema_version",
        "cases", "facts", "evidence", "drafts", "delegation_grants",
        "case_events", "audit_events", "operations",
        "legal_issues", "applicable_laws", "citations",
        "strategies", "timeline_events", "trust_reports",
        "user_goals",
    }

# After (Proposed changes)
    ALL_TABLES = {
        "schema_version",
        "cases", "facts", "fact_corrections", "evidence", "drafts", "delegation_grants",
        "case_events", "audit_events", "operations",
        "legal_issues", "applicable_laws", "citations",
        "strategies", "timeline_events", "trust_reports",
        "user_goals",
    }
```

### 3.2 `TestIndexes.REQUIRED_INDEXES` Update
We add `"idx_fact_corrections_case"` to the set of required indexes.

```python
# Before (packages/database/tests/test_schema.py:430-450)
    REQUIRED_INDEXES = {
        "idx_cases_owner",
        "idx_cases_state",
        "idx_facts_case",
        "idx_facts_status",
        "idx_evidence_case",
        "idx_drafts_case",
        "idx_case_events_case",
        "idx_case_events_type",
        "idx_operations_case",
        "idx_audit_case",
        "idx_grants_delegatee",
        "idx_grants_case",
        "idx_legal_issues_case",
        "idx_applicable_laws_case",
        "idx_citations_case",
        "idx_strategies_case",
        "idx_timeline_events_case",
        "idx_trust_reports_case",
        "idx_user_goals_case",
    }

# After (Proposed changes)
    REQUIRED_INDEXES = {
        "idx_cases_owner",
        "idx_cases_state",
        "idx_facts_case",
        "idx_facts_status",
        "idx_fact_corrections_case",
        "idx_evidence_case",
        "idx_drafts_case",
        "idx_case_events_case",
        "idx_case_events_type",
        "idx_operations_case",
        "idx_audit_case",
        "idx_grants_delegatee",
        "idx_grants_case",
        "idx_legal_issues_case",
        "idx_applicable_laws_case",
        "idx_citations_case",
        "idx_strategies_case",
        "idx_timeline_events_case",
        "idx_trust_reports_case",
        "idx_user_goals_case",
    }
```

### 3.3 Test Replacement inside `TestFactsTable`
We replace `test_facts_superseded_by_references_another_fact` with a comprehensive test verifying the new schema and validation constraints.

```python
# Before (packages/database/tests/test_schema.py:189-207)
    def test_facts_superseded_by_references_another_fact(self):
        """Correction lineage: fact-2 supersedes fact-1."""
        self.conn.execute(
            "INSERT INTO facts (id, case_id, value, sensitivity, provenance, "
            "status, confidence, created_at) "
            "VALUES ('fact-1', 'c1', 'old', 'standard', '{}', "
            "'corrected', 0.5, '2026-07-15')"
        )
        self.conn.execute(
            "INSERT INTO facts (id, case_id, value, sensitivity, provenance, "
            "status, confidence, superseded_by_id, created_at) "
            "VALUES ('fact-2', 'c1', 'new', 'standard', '{}', "
            "'confirmed', 1.0, 'fact-1', '2026-07-15')"
        )
        row = self.conn.execute(
            "SELECT superseded_by_id FROM facts WHERE id='fact-2'"
        ).fetchone()
        self.assertEqual(row[0], "fact-1")

# After (Proposed changes)
    def test_fact_corrections_lineage_and_constraints(self):
        """Correction lineage: fact-2 corrects fact-1 via fact_corrections table."""
        # 1. Insert two facts
        self.conn.execute(
            "INSERT INTO facts (id, case_id, value, sensitivity, provenance, "
            "status, confidence, created_at) "
            "VALUES ('fact-1', 'c1', 'old', 'standard', '{}', "
            "'corrected', 0.5, '2026-07-15')"
        )
        self.conn.execute(
            "INSERT INTO facts (id, case_id, value, sensitivity, provenance, "
            "status, confidence, created_at) "
            "VALUES ('fact-2', 'c1', 'new', 'standard', '{}', "
            "'confirmed', 1.0, '2026-07-15')"
        )

        # 2. Insert correction record
        self.conn.execute(
            "INSERT INTO fact_corrections (case_id, fact_id, corrected_fact_id, created_at) "
            "VALUES ('c1', 'fact-2', 'fact-1', '2026-07-15')"
        )

        # 3. Query lineage
        row = self.conn.execute(
            "SELECT corrected_fact_id FROM fact_corrections WHERE fact_id='fact-2'"
        ).fetchone()
        self.assertEqual(row[0], "fact-1")

        # 4. Verify foreign key constraint (non-existent fact_id)
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO fact_corrections (case_id, fact_id, corrected_fact_id, created_at) "
                "VALUES ('c1', 'nonexistent', 'fact-1', '2026-07-15')"
            )

        # 5. Verify foreign key constraint (non-existent corrected_fact_id)
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO fact_corrections (case_id, fact_id, corrected_fact_id, created_at) "
                "VALUES ('c1', 'fact-2', 'nonexistent', '2026-07-15')"
            )

        # 6. Verify self-correction block (CHECK constraint)
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO fact_corrections (case_id, fact_id, corrected_fact_id, created_at) "
                "VALUES ('c1', 'fact-2', 'fact-2', '2026-07-15')"
            )

        # 7. Verify ON DELETE RESTRICT on facts
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("DELETE FROM facts WHERE id='fact-1'")
```

---

## 4. Verification Plan

1. **Schema Integrity Checks**: Ensure SQL parsing is successful and foreign keys are active.
2. **Table Existence Verification**: Execute `TestTableExistence` to confirm all 14 tables (including the new `fact_corrections` table) are recognized in the SQLite system table catalog.
3. **Index Coverage Verification**: Verify that the index count is correct and that `idx_fact_corrections_case` is created and correctly named in `sqlite_master`.
4. **Behavioral Constraint Verification**:
   - Verify that adding a correction record links the two facts correctly.
   - Verify that foreign key constraint violations are triggered when linking non-existent facts.
   - Verify that self-corrections are blocked via check constraints.
   - Verify that deleting a fact referenced by `fact_corrections` fails due to `ON DELETE RESTRICT`.
5. **Regression Verification**: Run the entire package test suite using:
   ```bash
   python3 -m unittest discover -s packages/database/tests
   ```
   to confirm all existing constraints (including case deletion limits, enum validations, and event/audit append-only properties) continue to pass.
