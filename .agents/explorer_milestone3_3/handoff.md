# Handoff Report - explorer_milestone3_3

## 1. Observation
- The current SQLite schema is defined in `packages/database/schema.py` where:
  - The `facts` table (lines 55–73) contains a column `superseded_by_id TEXT` and a foreign key constraint:
    ```sql
    FOREIGN KEY (case_id, superseded_by_id) REFERENCES facts(case_id, id)
    ```
  - The schema docstring (lines 13–15) mentions:
    ```python
    - superseded_by_id on facts for traceable correction lineage.
    ```
- In the frozen domain model (`packages/domain/entities.py`, lines 49–56), the `Fact` dataclass does not have a `superseded_by_id` property, meaning the domain model has no direct representation of this linkage.
- The schema test suite in `packages/database/tests/test_schema.py` defines:
  - `TestTableExistence.ALL_TABLES` (lines 40–47) listing 14 expected tables.
  - `TestIndexes.REQUIRED_INDEXES` (lines 430–450) listing 19 expected indexes.
  - `TestFactsTable.test_facts_table_has_all_columns` (lines 135–140) asserting `superseded_by_id` exists on `facts`.
  - `TestFactsTable.test_facts_superseded_by_references_another_fact` (lines 189–206) which validates the self-referential lineage.
- Running `python -m unittest packages/database/tests/test_schema.py` succeeds with:
  ```
  Ran 46 tests in 0.089s
  OK
  ```

## 2. Logic Chain
1. The domain entity `Fact` (Observation 2) is immutable and contains no self-referencing column `superseded_by_id`.
2. Therefore, any database mapping that requires persisting a `superseded_by_id` column on the `facts` table is incompatible with rebuilding the `Case` aggregate from its domain entities (Observation 2).
3. To represent the fact correction lineage without modifying the frozen domain layer, we must separate the correction linkage into a dedicated relational table, `fact_corrections` (Requirement R6).
4. The `fact_corrections` table requires a composite primary key `(case_id, old_fact_id, new_fact_id)` and foreign key references back to the parent `cases` and `facts` tables with `ON DELETE RESTRICT` (to ensure alignment with the database's CAS / tombstone architecture).
5. A check constraint `CHECK (old_fact_id != new_fact_id)` prevents circular corrections (self-referencing corrections).
6. To verify the new table's existence, indexes, constraints, and query capability, the test file `packages/database/tests/test_schema.py` must be updated (Observation 3) to assert `fact_corrections` in `ALL_TABLES`, assert its index `idx_fact_corrections_case` in `REQUIRED_INDEXES`, remove the defunct `superseded_by_id` from the facts columns check, and replace `test_facts_superseded_by_references_another_fact` with `test_fact_corrections_lineage`.

## 3. Caveats
- The domain aggregate `Case` contains a `correct_fact` method, but does not persist lineage in Python objects. The lineage is stored in the database transaction using domain events (`FactCorrected`) written during command handling. The persistence adapter (implementer layer) is assumed to capture the `FactCorrected` event payload (specifically `old_fact_id` and `new_fact_id`) and write to `fact_corrections` during `CaseRepository.save()`.

## 4. Conclusion
The database schema can support fact corrections lineage by removing the `superseded_by_id` column and foreign key from the `facts` table and introducing a separate `fact_corrections` join table with a CHECK constraint and supporting index. This cleanly separates domain logic from relational representation, fully resolving Requirement R6.

## 5. Verification Method
After implementing the proposed changes in `schema.py` and `test_schema.py` (documented in `analysis.md`), run the schema test suite to verify:
```bash
python -m unittest packages.database.tests.test_schema -v
```
**Expected Outcome:**
- All tests (including the new `test_fact_corrections_lineage`, the updated table existence, and the index verification tests) pass cleanly.
- No SQLite `IntegrityError` is raised except when specifically testing invalid foreign keys or the `old_fact_id != new_fact_id` CHECK constraint.
