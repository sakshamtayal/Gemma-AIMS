# Handoff Report — Milestone 3: Fact Lineage & Test Pass (Exploration Phase)

## 1. Observation
I observed the following files and outputs:
- **`packages/database/schema.py`**:
  - The `facts` table is defined as:
    ```sql
    55: CREATE TABLE facts (
    ...
    68:     superseded_by_id  TEXT,
    ...
    72:     FOREIGN KEY (case_id, superseded_by_id) REFERENCES facts(case_id, id)
    73: );
    ```
- **`packages/database/tests/test_schema.py`**:
  - The expected tables lists:
    ```python
    40:     ALL_TABLES = {
    41:         "schema_version",
    42:         "cases", "facts", "evidence", "drafts", "delegation_grants",
    ...
    ```
  - The required indexes list is defined at lines 430-450.
  - The correction lineage test is defined as:
    ```python
    189:     def test_facts_superseded_by_references_another_fact(self):
    190:         """Correction lineage: fact-2 supersedes fact-1."""
    ...
    ```
- **Terminal Execution**:
  - Run command `python3 -m unittest discover -s packages/database/tests` succeeded:
    ```
    Ran 76 tests in 0.112s
    OK
    ```

## 2. Logic Chain
1. *Requirement R6*: Replace `superseded_by_id` with `fact_corrections` table.
   - *Design choice*: Removing `superseded_by_id` from the `facts` schema satisfies the need to keep facts immutable and decouples state from relational mapping.
   - *Table `fact_corrections`*: We design it with composite primary key `(case_id, fact_id, corrected_fact_id)` and two composite foreign keys back to `facts(case_id, id)` using `ON DELETE RESTRICT`. A check constraint prevents self-correction. An index `idx_fact_corrections_case` optimizes case-scoped retrieval.
2. *Requirement 2 & 3*: Propose exact changes to `schema.py` and `test_schema.py`.
   - *Observation*: Adding `"fact_corrections"` to `ALL_TABLES` and `"idx_fact_corrections_case"` to `REQUIRED_INDEXES` satisfies system contract tests.
   - *Observation*: Replacing the test `test_facts_superseded_by_references_another_fact` with `test_fact_corrections_lineage_and_constraints` verifies all constraints (successful link, non-existent foreign keys, self-correction CHECK, and restrict delete).

## 3. Caveats
- Since this is a read-only investigation, the proposed changes are not applied directly. The implementation phase must carry them out.
- The downstream Python code (e.g. repositories/mappers) is assumed not to reference `superseded_by_id` yet, as none was found in the grep query.

## 4. Conclusion
The proposed changes structurally align with the project design requirements. Introducing `fact_corrections` with composite keys and strong check constraints successfully replaces `superseded_by_id`.

## 5. Remaining Work
- Implement the proposed changes in `packages/database/schema.py`.
- Implement the proposed test updates in `packages/database/tests/test_schema.py`.
- Run the schema tests to verify completion.

## 6. Verification Method
- Execute the test discover command:
  ```bash
  python3 -m unittest discover -s packages/database/tests
  ```
- Confirm the `fact_corrections` table and its check/FK constraints are correctly tested.
