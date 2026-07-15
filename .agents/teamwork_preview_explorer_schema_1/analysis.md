# Database Schema and Domain Enum Mismatch Analysis

## Executive Summary
This analysis identifies all mismatches between the SQLite database schema CHECK constraints defined in `packages/database/schema.py` and the domain enums defined in `packages/domain/value_objects.py` and `packages/domain/lifecycle.py`. We found 11 distinct enum discrepancies, ranging from casing differences (e.g., `CaseState`) to completely divergent status sets (e.g., `LegalIssueStatus`), which present a risk of database insertion failures or inconsistent data validation.

---

## Mismatch Inventory

The table below catalogs every mismatch identified between the database check constraints and domain enums:

| Table.Column | SQLite CHECK Constraint Values | Python Domain Enum Class | Mismatch Details |
| :--- | :--- | :--- | :--- |
| **`cases.jurisdiction`**<br>**`legal_issues.jurisdiction`** | `'IN'`, `'IN-DL'`, `'IN-MH'`, `'IN-KA'`, `'IN-TN'`, `'IN-WB'`, `'IN-GJ'`, `'IN-UP'`, `'IN-RJ'`, `'IN-OTHER'` | `Jurisdiction` | **DB-only value**: `'IN-OTHER'` is in the DB check constraints but is not represented in the Python `Jurisdiction` enum. |
| **`cases.retention_state`** | `'active'`, `'standard_3yr'`, `'standard_7yr'`, `'permanent'` | `RetentionState` | **Value discrepancy & naming mismatch**: <br>- DB has `'active'` (not in Python).<br>- DB has `'standard_7yr'`, whereas Python has `"extended_7yr"`. |
| **`cases.state`** | `'open'`, `'intake'`, `'researching'`, `'planning'`, `'drafting'`, `'review'`, `'closed'`, `'escalated'`, `'archived'` | `CaseState` | **Casing mismatch**: <br>- DB expects all-lowercase values (`'open'`, `'intake'`, etc.).<br>- Python expects Title Case values (`'Open'`, `'Intake'`, etc.). |
| **`facts.sensitivity`** | `'standard'`, `'sensitive'`, `'highly_sensitive'` | `Sensitivity` | **Divergent values**: <br>- DB has `'highly_sensitive'`, but Python has `"restricted"`. |
| **`evidence.access_scope`** | `'case_private'`, `'case_shared'`, `'public'` | `AccessScope` | **Divergent values**:<br>- DB has `'case_shared'` and `'public'`.<br>- Python has `"legal_aid"` and `"public_record"`. |
| **`evidence.parser_state`** | `'raw'`, `'parsing'`, `'parsed'`, `'quarantined'`, `'certified'` | `EvidenceParserState` | **Divergent values**:<br>- DB-only values: `'raw'`, `'parsing'`, `'certified'`.<br>- Python-only value: `"pending"`. |
| **`drafts.verification_state`** | `'pending'`, `'in_progress'`, `'verified'`, `'failed'` | `VerificationState` | **Divergent values**:<br>- DB-only values: `'in_progress'`, `'verified'`.<br>- Python-only value: `"passed"`. |
| **`drafts.approval_state`** | `'draft'`, `'pending_review'`, `'approved'`, `'rejected'` | `ApprovalState` | **DB-only values**: `'pending_review'` and `'rejected'` are in the DB check constraints but not in the Python `ApprovalState` enum. |
| **`legal_issues.status`** | `'open'`, `'analyzing'`, `'classified'`, `'resolved'`, `'escalated'` | `LegalIssueStatus` | **Complete discrepancy**:<br>- DB has: `'open'`, `'analyzing'`, `'classified'`, `'resolved'`, `'escalated'`.<br>- Python has: `"candidate"`, `"active"`, `"ruled_out"`. |
| **`strategies.action_risk`**<br>**`trust_reports.risk`** | `'low'`, `'medium'`, `'high'`, `'critical'` | `RiskLevel` | **Divergent values**:<br>- DB has: `'low'`, `'medium'`, `'critical'`.<br>- Python has: `"routine"`, `"sensitive"`, `"emergency"`. <br>- Only `'high'` is common to both. |
| **`timeline_events.date_certainty`** | `'certain'`, `'approximate'`, `'unknown'` | `DateCertainty` | **Divergent values**:<br>- DB has `'unknown'` (not in Python).<br>- Python has `"estimated"` (not in DB). |

---

## Detailed Evidence Chain

### 1. Jurisdiction
* **Observation**: `packages/database/schema.py` line 34-35 defines `jurisdiction CHECK (jurisdiction IN ('IN', 'IN-DL', 'IN-MH', 'IN-KA', 'IN-TN', 'IN-WB', 'IN-GJ', 'IN-UP', 'IN-RJ', 'IN-OTHER'))`. Same for `legal_issues.jurisdiction` on line 185-187.
* **Observation**: `packages/domain/value_objects.py` lines 91-101 defines `Jurisdiction` values as `"IN"`, `"IN-DL"`, `"IN-MH"`, `"IN-KA"`, `"IN-TN"`, `"IN-WB"`, `"IN-GJ"`, `"IN-UP"`, `"IN-RJ"`. There is no `"IN-OTHER"`.
* **Logical Inference**: Database writes using `"IN-OTHER"` would crash the domain tier if deserialized, and the domain tier cannot produce `"IN-OTHER"`.

### 2. Retention State
* **Observation**: `packages/database/schema.py` line 38 defines `retention_state CHECK (retention_state IN ('active', 'standard_3yr', 'standard_7yr', 'permanent'))`.
* **Observation**: `packages/domain/value_objects.py` lines 85-89 defines `RetentionState` as `"standard_3yr"`, `"extended_7yr"`, and `"permanent"`.
* **Logical Inference**: 
  - Attempts to save `'extended_7yr'` from Python to DB will fail with a SQLite check constraint violation.
  - Attempts to load `'active'` or `'standard_7yr'` from DB will fail to deserialize into the Python enum.

### 3. Case State (Casing mismatch)
* **Observation**: `packages/database/schema.py` line 40-41 defines `state CHECK (state IN ('open', 'intake', 'researching', 'planning', 'drafting', 'review', 'closed', 'escalated', 'archived'))`.
* **Observation**: `packages/domain/lifecycle.py` lines 6-15 defines `CaseState` values as `"Open"`, `"Intake"`, `"Researching"`, `"Planning"`, `"Drafting"`, `"Review"`, `"Closed"`, `"Archived"`, `"Escalated"`.
* **Logical Inference**: Any attempt to write a Python `CaseState` value directly (e.g., `"Open"`) will fail the SQLite lowercase CHECK constraint. 

### 4. Sensitivity
* **Observation**: `packages/database/schema.py` line 60 defines `sensitivity CHECK (sensitivity IN ('standard', 'sensitive', 'highly_sensitive'))`.
* **Observation**: `packages/domain/value_objects.py` lines 73-77 defines `Sensitivity` as `"standard"`, `"sensitive"`, `"restricted"`.
* **Logical Inference**:
  - Python `"restricted"` fails the DB check.
  - DB `'highly_sensitive'` cannot be mapped to a Python enum value.

### 5. Access Scope
* **Observation**: `packages/database/schema.py` line 87 defines `access_scope CHECK (access_scope IN ('case_private', 'case_shared', 'public'))`.
* **Observation**: `packages/domain/value_objects.py` lines 79-83 defines `AccessScope` as `"case_private"`, `"legal_aid"`, `"public_record"`.
* **Logical Inference**: Completely mismatched sets except for `"case_private"`. Python `"legal_aid"` and `"public_record"` fail DB constraints.

### 6. Evidence Parser State
* **Observation**: `packages/database/schema.py` line 89 defines `parser_state CHECK (parser_state IN ('raw', 'parsing', 'parsed', 'quarantined', 'certified'))`.
* **Observation**: `packages/domain/value_objects.py` lines 32-36 defines `EvidenceParserState` as `"pending"`, `"parsed"`, `"quarantined"`.
* **Logical Inference**:
  - DB values `'raw'`, `'parsing'`, and `'certified'` do not exist in domain logic.
  - Python `"pending"` will trigger a SQLite check constraint violation.

### 7. Verification State
* **Observation**: `packages/database/schema.py` line 105-106 defines `verification_state CHECK (verification_state IN ('pending', 'in_progress', 'verified', 'failed'))`.
* **Observation**: `packages/domain/value_objects.py` lines 56-60 defines `VerificationState` as `"pending"`, `"passed"`, `"failed"`.
* **Logical Inference**:
  - Python `"passed"` fails DB validation.
  - DB `'in_progress'` and `'verified'` fail domain serialization.

### 8. Approval State
* **Observation**: `packages/database/schema.py` line 108-109 defines `approval_state CHECK (approval_state IN ('draft', 'pending_review', 'approved', 'rejected'))`.
* **Observation**: `packages/domain/value_objects.py` lines 62-65 defines `ApprovalState` as `"draft"`, `"approved"`.
* **Logical Inference**: DB permits `'pending_review'` and `'rejected'` which are unrecognized in Python.

### 9. Legal Issue Status
* **Observation**: `packages/database/schema.py` line 190-191 defines `status CHECK (status IN ('open', 'analyzing', 'classified', 'resolved', 'escalated'))`.
* **Observation**: `packages/domain/value_objects.py` lines 50-54 defines `LegalIssueStatus` as `"candidate"`, `"active"`, `"ruled_out"`.
* **Logical Inference**: Complete mismatch. No overlapping values. Any write will fail.

### 10. Risk Level
* **Observation**: `packages/database/schema.py` lines 250 (`strategies.action_risk`) and 287 (`trust_reports.risk`) check for `('low', 'medium', 'high', 'critical')`.
* **Observation**: `packages/domain/value_objects.py` lines 7-11 defines `RiskLevel` as `"routine"`, `"sensitive"`, `"high"`, `"emergency"`.
* **Logical Inference**: Python `"routine"`, `"sensitive"`, `"emergency"` fail DB constraints. DB `'low'`, `'medium'`, `'critical'` fail Python enums.

### 11. Date Certainty
* **Observation**: `packages/database/schema.py` line 265 defines `date_certainty CHECK (date_certainty IN ('certain', 'approximate', 'unknown'))`.
* **Observation**: `packages/domain/value_objects.py` lines 38-41 defines `DateCertainty` as `"certain"`, `"approximate"`, `"estimated"`.
* **Logical Inference**:
  - Python `"estimated"` fails DB check constraint.
  - DB `'unknown'` is not a valid Python enum value.

---

## Recommended Fix Strategy

Because the domain model represents the core business rules and user-facing requirements, the **Domain Enums** must act as the single source of truth. SQLite schemas and CHECK constraints should be updated to align exactly with the Domain Enums.

### Recommended Changes:

1. **Update `packages/database/schema.py`**:
   - **`cases.jurisdiction` / `legal_issues.jurisdiction`**:
     ```sql
     CHECK (jurisdiction IN ('IN', 'IN-DL', 'IN-MH', 'IN-KA', 'IN-TN', 'IN-WB', 'IN-GJ', 'IN-UP', 'IN-RJ'))
     ```
   - **`cases.retention_state`**:
     ```sql
     CHECK (retention_state IN ('standard_3yr', 'extended_7yr', 'permanent'))
     ```
   - **`cases.state`**:
     ```sql
     CHECK (state IN ('Open', 'Intake', 'Researching', 'Planning', 'Drafting', 'Review', 'Closed', 'Escalated', 'Archived'))
     ```
   - **`facts.sensitivity`**:
     ```sql
     CHECK (sensitivity IN ('standard', 'sensitive', 'restricted'))
     ```
   - **`evidence.access_scope`**:
     ```sql
     CHECK (access_scope IN ('case_private', 'legal_aid', 'public_record'))
     ```
   - **`evidence.parser_state`**:
     ```sql
     CHECK (parser_state IN ('pending', 'parsed', 'quarantined'))
     ```
   - **`drafts.verification_state`**:
     ```sql
     CHECK (verification_state IN ('pending', 'passed', 'failed'))
     ```
   - **`drafts.approval_state`**:
     ```sql
     CHECK (approval_state IN ('draft', 'approved'))
     ```
   - **`legal_issues.status`**:
     ```sql
     CHECK (status IN ('candidate', 'active', 'ruled_out'))
     ```
   - **`strategies.action_risk` / `trust_reports.risk`**:
     ```sql
     CHECK (action_risk IN ('routine', 'sensitive', 'high', 'emergency')) -- rename strategies.action_risk/trust_reports.risk check constraint values
     ```
   - **`timeline_events.date_certainty`**:
     ```sql
     CHECK (date_certainty IN ('certain', 'approximate', 'estimated'))
     ```

2. **Update `packages/database/tests/test_schema.py`**:
   - Update tests like `test_valid_states` and `test_valid_risks` to verify the correct domain-aligned values.
   - For example, update `test_valid_states` to test `['Open','Intake', ...]` and `test_valid_risks` to test `['routine','sensitive','high','emergency']`.

3. **Prevent Future Drift**:
   - Write a contract validation test that dynamically reads all domain enums and checks them against the database schema DDL via reflection, or directly checks that the set of enum values is correctly reflected in database metadata. This ensures compile-time/test-time sync enforcement.
