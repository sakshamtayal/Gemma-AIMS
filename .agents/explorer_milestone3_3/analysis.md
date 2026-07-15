# Milestone 3 Analysis: Fact Lineage & Test Pass

## Executive Summary
This analysis proposes the exact database schema and test changes to implement the Fact Lineage requirement (R6) for Milestone 3. Specifically, it shifts the representation of fact corrections from a self-referencing `superseded_by_id` column on the `facts` table to a dedicated `fact_corrections` join table, aligning with the frozen domain model where `Fact` entities do not hold superseded references.

---

## 1. Problem Statement & Rationale
Under the current schema, the `facts` table defines a self-referencing column `superseded_by_id` and a foreign key constraint to model fact correction lineages. 

However, this design violates the domain boundaries because:
1. The domain aggregate `Case.correct_fact(old_fact_id, new_fact, ...)` behaves as an append-only operation that marks the old fact's status as `corrected` and adds the new fact as a separate entity.
2. The frozen `Fact` class (`packages/domain/entities.py`, lines 49-56) has no concept of `superseded_by_id` or any self-referencing property. As a result, the `CaseRepository.save()` implementation cannot populate a `superseded_by_id` column on the `facts` table from the in-memory aggregate state alone.
3. Decoupling the fact corrections lineage into an independent relation table (`fact_corrections`) preserves the integrity of the immutable `facts` projection, while still enforcing case-scoped referential integrity and tracking historical lineages.

---

## 2. Proposed Changes to `packages/database/schema.py`

### 2.1 Remove `superseded_by_id` from the `facts` Table
We will remove the `superseded_by_id` column and its corresponding foreign key constraint from the `facts` table definition.

**Before:**
```sql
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
```

**After:**
```sql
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

---

### 2.2 Define the `fact_corrections` Table and Index
We will add the `fact_corrections` table schema directly below the `facts` table (and its indexes), enforcing:
- Composite primary key on `(case_id, old_fact_id, new_fact_id)` to ensure unique correction relationships.
- Foreign keys back to `cases` and `facts` using composite references, protected by `ON DELETE RESTRICT` (to support the tombstone architecture).
- A domain check constraint: `CHECK (old_fact_id != new_fact_id)` to prevent a fact from correcting itself.
- A composite index `idx_fact_corrections_case` for case-scoped query performance.

**Proposed SQL Snippet:**
```sql
-- ---------------------------------------------------------------------------
-- 2.5 FACT CORRECTIONS — fact correction lineage (R6)
-- ---------------------------------------------------------------------------
CREATE TABLE fact_corrections (
    case_id      TEXT NOT NULL,
    old_fact_id  TEXT NOT NULL,
    new_fact_id  TEXT NOT NULL,
    created_at   TEXT NOT NULL,
    PRIMARY KEY (case_id, old_fact_id, new_fact_id),
    FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE RESTRICT,
    FOREIGN KEY (case_id, old_fact_id) REFERENCES facts(case_id, id) ON DELETE RESTRICT,
    FOREIGN KEY (case_id, new_fact_id) REFERENCES facts(case_id, id) ON DELETE RESTRICT,
    CHECK (old_fact_id != new_fact_id)
);

CREATE INDEX idx_fact_corrections_case ON fact_corrections(case_id);
```

Also, update the module docstring at line 14:
- **Before:** `  - superseded_by_id on facts for traceable correction lineage.`
- **After:** `  - fact_corrections table for traceable correction lineage.`

---

## 3. Proposed Changes to `packages/database/tests/test_schema.py`

### 3.1 Update Table Existence List
Add `"fact_corrections"` to the `TestTableExistence.ALL_TABLES` set.

**Before:**
```python
    ALL_TABLES = {
        "schema_version",
        "cases", "facts", "evidence", "drafts", "delegation_grants",
        "case_events", "audit_events", "operations",
        "legal_issues", "applicable_laws", "citations",
        "strategies", "timeline_events", "trust_reports",
        "user_goals",
    }
```

**After:**
```python
    ALL_TABLES = {
        "schema_version",
        "cases", "facts", "fact_corrections", "evidence", "drafts", "delegation_grants",
        "case_events", "audit_events", "operations",
        "legal_issues", "applicable_laws", "citations",
        "strategies", "timeline_events", "trust_reports",
        "user_goals",
    }
```

---

### 3.2 Update Index Coverage List
Add `"idx_fact_corrections_case"` to the `TestIndexes.REQUIRED_INDEXES` set.

**Before:**
```python
    REQUIRED_INDEXES = {
        "idx_cases_owner",
        "idx_cases_state",
        "idx_facts_case",
        "idx_facts_status",
        "idx_evidence_case",
        ...
```

**After:**
```python
    REQUIRED_INDEXES = {
        "idx_cases_owner",
        "idx_cases_state",
        "idx_facts_case",
        "idx_facts_status",
        "idx_fact_corrections_case",
        "idx_evidence_case",
        ...
```

---

### 3.3 Update `TestFactsTable` Expected Columns
Remove `"superseded_by_id"` from the expected columns list in `test_facts_table_has_all_columns`.

**Before:**
```python
    def test_facts_table_has_all_columns(self):
        cursor = self.conn.execute("PRAGMA table_info(facts)")
        columns = {row[1] for row in cursor.fetchall()}
        expected = {"id", "case_id", "value", "sensitivity", "provenance",
                    "status", "confidence", "superseded_by_id", "created_at"}
        self.assertEqual(columns, expected)
```

**After:**
```python
    def test_facts_table_has_all_columns(self):
        cursor = self.conn.execute("PRAGMA table_info(facts)")
        columns = {row[1] for row in cursor.fetchall()}
        expected = {"id", "case_id", "value", "sensitivity", "provenance",
                    "status", "confidence", "created_at"}
        self.assertEqual(columns, expected)
```

---

### 3.4 Replace the Lineage Test
Replace `test_facts_superseded_by_references_another_fact` with `test_fact_corrections_lineage` to assert the correct behavior of the new table structure.

**Before:**
```python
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
```

**After:**
```python
    def test_fact_corrections_lineage(self):
        """Verify the fact_corrections table constraints, foreign keys, and queries."""
        # Insert two facts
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

        # Insert correction record
        self.conn.execute(
            "INSERT INTO fact_corrections (case_id, old_fact_id, new_fact_id, created_at) "
            "VALUES ('c1', 'fact-1', 'fact-2', '2026-07-15')"
        )

        # Query to verify the correction relation
        row = self.conn.execute(
            "SELECT old_fact_id, new_fact_id FROM fact_corrections WHERE case_id='c1'"
        ).fetchone()
        self.assertEqual(row[0], "fact-1")
        self.assertEqual(row[1], "fact-2")

        # Verify CHECK constraint that old_fact_id != new_fact_id
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO fact_corrections (case_id, old_fact_id, new_fact_id, created_at) "
                "VALUES ('c1', 'fact-1', 'fact-1', '2026-07-15')"
            )

        # Verify foreign key constraint for non-existent case_id
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO fact_corrections (case_id, old_fact_id, new_fact_id, created_at) "
                "VALUES ('nonexistent', 'fact-1', 'fact-2', '2026-07-15')"
            )

        # Verify foreign key constraint for non-existent old_fact_id
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO fact_corrections (case_id, old_fact_id, new_fact_id, created_at) "
                "VALUES ('c1', 'nonexistent', 'fact-2', '2026-07-15')"
            )

        # Verify foreign key constraint for non-existent new_fact_id
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO fact_corrections (case_id, old_fact_id, new_fact_id, created_at) "
                "VALUES ('c1', 'fact-1', 'nonexistent', '2026-07-15')"
            )
```

Also, update references to `superseded_by_id` in docstrings:
- Module docstring (line 12): Change `superseded_by_id` to `fact_corrections`.
- `TestFactsTable` docstring (line 121): Change `superseded_by_id` to `fact_corrections`.

---

## 4. Verification Plan
To verify the changes once applied:
1. Ensure unit tests are run using the standard project command:
   ```bash
   python -m unittest packages.database.tests.test_schema -v
   ```
2. Confirm the number of successful tests has increased or remained clean (46 tests initially passed before changes).
3. Validate that foreign keys are strictly checked (`PRAGMA foreign_keys = ON`) during test runs.
