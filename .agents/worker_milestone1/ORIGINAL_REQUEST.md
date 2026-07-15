## 2026-07-15T04:02:54Z
You are the Worker subagent for Milestone 1: Enum & Child Schema Alignment.
Your goal is to implement the schema and test corrections required for Milestone 1:
1. Modify `packages/database/schema.py`:
   - Align enums with `packages/domain/value_objects.py` and `packages/domain/lifecycle.py`:
     * cases.jurisdiction CHECK: remove 'IN-OTHER'.
     * cases.retention_state CHECK: remove 'active' and 'standard_7yr', add 'extended_7yr'.
     * cases.state CHECK: change to Title Case ('Open', 'Intake', 'Researching', 'Planning', 'Drafting', 'Review', 'Closed', 'Escalated', 'Archived').
     * facts.sensitivity CHECK: remove 'highly_sensitive', add 'restricted'.
     * evidence.access_scope CHECK: remove 'case_shared' and 'public', add 'legal_aid' and 'public_record'.
     * evidence.parser_state CHECK: remove 'raw', 'parsing', 'certified', add 'pending'.
     * drafts.verification_state CHECK: remove 'in_progress' and 'verified', add 'passed'.
     * drafts.approval_state CHECK: remove 'pending_review' and 'rejected'.
     * legal_issues.jurisdiction CHECK: remove 'IN-OTHER'.
     * legal_issues.status CHECK: change to ('candidate', 'active', 'ruled_out').
     * strategies.action_risk CHECK: change to ('routine', 'sensitive', 'high', 'emergency').
     * timeline_events.date_certainty CHECK: remove 'unknown', add 'estimated'.
     * trust_reports.risk CHECK: change to ('routine', 'sensitive', 'high', 'emergency').
   - Add `user_goals` table:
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
2. Modify `packages/database/tests/test_schema.py`:
   - Add `"user_goals"` to `TestTableExistence.ALL_TABLES`.
   - Add `"idx_user_goals_case"` to `TestIndexes.REQUIRED_INDEXES`.
   - Change all test inserts using case state `'open'` to use title-cased `'Open'`.
   - In `TestCasesTable.test_cases_accepts_all_valid_states`, change the state list to Title Case:
     `valid_states = ['Open', 'Intake', 'Researching', 'Planning', 'Drafting', 'Review', 'Closed', 'Escalated', 'Archived']`
   - In `TestStrategiesTable.test_strategies_accepts_all_valid_risk_levels`, update risk levels to `['routine', 'sensitive', 'high', 'emergency']`.
   - Add the `TestUserGoalsTable` test class.
3. Run the unit tests via terminal command `python -m unittest packages.database.tests.test_schema -v` and verify they pass (or see what fails). Note: since we haven't done Milestone 2 and 3 yet, make sure the test changes focus only on enum alignment and user_goals additions, preserving other elements for now.
4. Write your work summary, command run output, and status in `handoff.md` in your working directory: /home/lakshay/Desktop/projects/gemma/.agents/worker_milestone1/
