## 2026-07-14T22:36:43Z

Read packages/database/schema.py, packages/database/tests/test_schema.py, and docs/DATABASE_IMPLEMENTATION_PLAN.md.
Focus on Milestone 3: Fact Lineage & Test Pass.
We need to:
1. Design the `fact_corrections` table to represent fact corrections lineage without relying on `superseded_by_id` column in the `facts` table (R6).
2. Propose the exact changes to `packages/database/schema.py`:
   - Remove `superseded_by_id` column and the foreign key referencing it from the `facts` table.
   - Define `fact_corrections` table schema, composite primary keys, foreign key restraints, and indexes.
3. Propose the exact changes to `packages/database/tests/test_schema.py`:
   - Add `"fact_corrections"` to `TestTableExistence.ALL_TABLES`.
   - Add `"idx_fact_corrections_case"` to `TestIndexes.REQUIRED_INDEXES`.
   - Replace the `test_facts_superseded_by_references_another_fact` test with a test verifying the new `fact_corrections` table constraints and query.
4. Ensure we have all tables and triggers validated.
Write your analysis to `analysis.md` in your working directory: /home/lakshay/Desktop/projects/gemma/.agents/explorer_milestone3_1/
Do not write or modify python code. Report back when your analysis is written.
