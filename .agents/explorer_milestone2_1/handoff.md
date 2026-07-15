# Handoff Report — Milestone 2: Operations & Triggers

This report provides the findings and logic supporting the proposed schema and test changes for Milestone 2 of NyayaBot's database implementation.

---

## 1. Observation

* **Operations Requirements**: `docs/DATABASE_IMPLEMENTATION_PLAN.md` line 102 specifies:
  > `| operations | idempotency key unique in Case scope, command type, request digest, status, result revision, result reference, timestamps | exactly-once observable command behavior under retries |`
* **Current Event Table Name**: `packages/database/schema.py` lines 142–153 defines `domain_events` instead of `case_events`:
  ```sql
  CREATE TABLE domain_events (
      event_id          TEXT PRIMARY KEY,
      case_id           TEXT NOT NULL,
      revision          INTEGER NOT NULL,
      ...
  ```
* **Current Deletion Test**: `packages/database/tests/test_schema.py` lines 389-394 asserts that childless cases can be deleted:
  ```python
  def test_delete_case_allowed_when_no_children(self):
      """A case with zero child rows CAN be deleted (edge case for tests)."""
      self.conn.execute("DELETE FROM cases WHERE id='c1'")
      row = self.conn.execute("SELECT id FROM cases WHERE id='c1'").fetchone()
      self.assertIsNone(row)
  ```
* **Existing Schema Tests Execution**: Checked using terminal command:
  `python -m unittest packages/database/tests/test_schema.py`
  Result: `Ran 38 tests in 0.064s. OK.`

---

## 2. Logic Chain

1. **Idempotency Key Uniqueness Scoping**: By defining `PRIMARY KEY (case_id, idempotency_key)` on the `operations` table, we ensure that an `idempotency_key` is unique within the context of a single `case_id`, permitting reuse across different Cases if necessary while strictly enforcing retry-safety on individual Cases.
2. **Deletion Prevention via Trigger**: To enforce R4 (Enforce Case Tombstone Deletion), a `BEFORE DELETE` trigger on `cases` containing a `SELECT RAISE(ABORT, 'error_message')` statement intercepts SQL `DELETE` operations on any Case (regardless of whether they have children). In Python's `sqlite3` driver, this raise action propagates as a `sqlite3.IntegrityError`.
3. **Renaming domain_events and Indexes**: Renaming the table `domain_events` to `case_events` directly satisfies R5. The associated index names are renamed to `idx_case_events_case` and `idx_case_events_type` for clarity and consistency. Adding the column `payload_digest TEXT NOT NULL` ensures cryptographic integrity checks can be recorded.
4. **Append-Only Triggers**: Appending triggers on `BEFORE UPDATE` and `BEFORE DELETE` for both `case_events` and `audit_events` with `RAISE(ABORT)` prevents out-of-band manipulation of audit trails and event histories.
5. **Test Inversion**: The current test `test_delete_case_allowed_when_no_children` is directly invalidated by the deletion-blocking trigger constraint. It must be updated to expect a `sqlite3.IntegrityError` (or `sqlite3.OperationalError`).

---

## 3. Caveats

* **Uninvestigated Areas**: Actual Python repository integration (`CaseRepository.save` execution logic) was not implemented, as this is a read-only investigation.
* **Assumptions**: We assume that any cryptographic digests stored in `payload_digest` are generated prior to saving by the database adapter. We assume the environment runs Python 3.11+ and SQLite 3.38+ (already verified by JSON verification tests).

---

## 4. Conclusion

We have completed the investigation and fully formulated:
1. The SQL definition for the `operations` table.
2. The trigger `cases_prevent_delete` to block direct deletion of cases.
3. The table renaming logic and `payload_digest` column definition for `case_events`.
4. The immutability (append-only) triggers on `case_events` and `audit_events`.
5. The complete suite of updated test assertions and mock cases for `packages/database/tests/test_schema.py`.

All specifications are detailed in `analysis.md` in this directory.

---

## 5. Verification Method

To verify these changes after implementation:
1. Apply the schema modifications in `packages/database/schema.py` and the proposed test updates in `packages/database/tests/test_schema.py` (refer to `analysis.md` for exact code blocks).
2. Execute the test command:
   ```bash
   python -m unittest packages/database/tests/test_schema.py -v
   ```
3. Verify that all tests pass cleanly, confirming triggers block operations and the new `operations` table conforms to constraints.
