# Handoff Report: Milestone 3 - Fact Lineage & Test Pass

## 1. Observation
- In `packages/database/schema.py` (lines 68 and 72), the facts table uses `superseded_by_id` to establish self-referential parent-child correction links:
  - `superseded_by_id  TEXT,` (line 68)
  - `FOREIGN KEY (case_id, superseded_by_id) REFERENCES facts(case_id, id)` (line 72)
- In `packages/database/tests/test_schema.py` (line 40), `ALL_TABLES` lists the 16 current tables.
- In `packages/database/tests/test_schema.py` (line 430), `REQUIRED_INDEXES` defines index names to check.
- In `packages/database/tests/test_schema.py` (lines 189-207), `test_facts_superseded_by_references_another_fact` checks that facts can point to another fact within the same case via `superseded_by_id`.
- Verified baseline tests via the terminal command:
  ```bash
  python3 -m unittest packages/database/tests/test_schema.py
  ```
  This command ran and reported `Ran 46 tests in 0.086s OK`.

## 2. Logic Chain
- Moving `superseded_by_id` out of `facts` requires dropping the self-referential column `superseded_by_id` and its foreign key constraint from `facts`.
- To preserve lineage tracking, we design a new `fact_corrections` table mapping `corrected_fact_id` and `correcting_fact_id` back to `facts(case_id, id)`.
- Using a composite primary key `(case_id, corrected_fact_id, correcting_fact_id)` and foreign key references ensures that corrections are unique per case and that both facts belong to the same case.
- Adding a `CHECK (corrected_fact_id != correcting_fact_id)` constraint ensures that a fact cannot correct itself.
- Placing `ON DELETE RESTRICT` on both foreign keys references ensures no dangling correction mappings are left if a fact is deleted.
- Adjusting `TestTableExistence.ALL_TABLES` to include `"fact_corrections"` and `TestIndexes.REQUIRED_INDEXES` to include `"idx_fact_corrections_case"` aligns the tests with the new schema objects.
- Replacing the obsolete test method in `test_schema.py` with `test_fact_corrections_defines_lineage` ensures validation of the junction table constraints, composite foreign keys, self-correction constraint, and `ON DELETE RESTRICT` logic.

## 3. Caveats
- No code modification of python source files was performed since this is a read-only investigation.
- The unit test validation assumes python standard `unittest` framework is run from the project root.

## 4. Conclusion
The proposed design is normalized, robust, and correctly separates correction lineage from core facts. Applying the provided `schema.patch` and `test_schema.patch` will fulfill Requirement R6 for Milestone 3, and running the unit tests will ensure correct integration.

## 5. Verification Method
- **Command to run**:
  ```bash
  python3 -m unittest packages/database/tests/test_schema.py
  ```
- **Files to inspect**:
  - `packages/database/schema.py`
  - `packages/database/tests/test_schema.py`
- **Invalidation conditions**:
  - If the database lacks SQLite support for `FOREIGN KEY` or standard `CHECK` constraints, or if foreign keys are disabled on connection (which is guarded in python).
