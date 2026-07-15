## 2026-07-14T22:37:47Z

You are the Worker subagent for Milestone 3: Fact Lineage & Test Pass.
Your goal is to implement the schema and test corrections required for Milestone 3:
1. Modify `packages/database/schema.py`:
   - Remove the `superseded_by_id` column and the foreign key referencing it from the `facts` table.
   - Add the `fact_corrections` table and index directly below the `facts` table block:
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
2. Modify `packages/database/tests/test_schema.py`:
   - Add `"fact_corrections"` to `TestTableExistence.ALL_TABLES`.
   - Add `"idx_fact_corrections_case"` to `TestIndexes.REQUIRED_INDEXES`.
   - In `TestFactsTable`, replace `test_facts_superseded_by_references_another_fact` with the new test:
     ```python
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
3. Run the unit tests via terminal command `python -m unittest packages.database.tests.test_schema -v` and verify they pass cleanly.
4. Write your work summary, command run output, and status in `handoff.md` in your working directory: /home/lakshay/Desktop/projects/gemma/.agents/worker_milestone3/
