# NyayaBot Domain Model

## Executive Summary
This document is the normative vocabulary and lifecycle model for NyayaBot. All architecture, API, database, UI, AI, and security documents reference these entities. No model output, chat transcript, vector embedding, or UI component is the source of truth for a Case.

## Design Rules
- A **Case** is the aggregate root and authorization boundary.
- State-changing work is represented by typed Case events and workflow transitions.
- Facts, evidence, authority, claims, drafts, and trust findings carry provenance and version data.
- A model may propose values; only validated Case commands create durable records.
- Public legal knowledge and private Case data are separate domains.

## Entity Map
```mermaid
erDiagram
  CASE ||--o{ USER_GOAL : contains
  CASE ||--o{ FACT : records
  CASE ||--o{ EVIDENCE : owns
  CASE ||--o{ LEGAL_ISSUE : classifies
  CASE ||--o{ STRATEGY : evaluates
  CASE ||--o{ TIMELINE_EVENT : orders
  CASE ||--o{ DRAFT : produces
  CASE ||--o{ TRUST_REPORT : assesses
  CASE ||--o{ SESSION : is_accessed_by
  CASE ||--o{ AUDIT_EVENT : emits
  LEGAL_ISSUE }o--o{ APPLICABLE_LAW : considers
  APPLICABLE_LAW ||--o{ CITATION : anchors
  STRATEGY ||--o{ CITATION : justifies
  DRAFT ||--o{ CITATION : references
  EVIDENCE ||--o{ FACT : supports
```

## Core Entities
| Entity | Meaning | Invariants |
|---|---|---|
| Case | citizen-owned legal-process workspace | one owner; jurisdiction/language/retention state; append-only history |
| User Goal | desired outcome stated by user | source text, language, intent, status; never silently rewritten |
| Fact | an atomic assertion relevant to the Case | value, sensitivity, provenance, status, confidence; may be unknown/contested |
| Evidence | user-provided or public artifact supporting facts | integrity hash, origin, access scope, parser/quarantine state |
| Legal Issue | candidate legal/process classification | jurisdiction, timeframe, status, alternative classifications |
| Applicable Law | authority considered for Case | authority/source version, effective period, applicability rationale |
| Citation | stable support link from proposition to authority anchor | resolves to immutable anchor; verification result required |
| Strategy | user-reviewable options and next actions | assumptions, dependencies, action risk, citations; never an autonomous order |
| Draft | template-derived artifact | template version, fact bindings, placeholders, verification and approval state |
| Timeline | ordered Case events/deadlines | source, date certainty, timezone, computation inputs |
| Trust Report | assurance findings for an artifact/strategy | coverage, freshness, fact completeness, privacy, risk, limitations |
| Session | time-bounded authenticated interaction context | actor, Case scope, consent, expiry, anti-replay state; owned by the session service and references a Case by ID |
| Audit Event | redacted append-only record | action, actor, component versions, policy result, correlation ID |

## Shared Value Objects
`Provenance` identifies user assertion, user confirmation, document extraction, deterministic calculation, authority source, or model proposal. `VersionBundle` identifies application, workflow, policy, model, corpus, template, and verifier versions. `ConsentGrant` specifies purpose, data classes, destination, expiry, and revocation. `AuthorityAnchor` identifies a source version plus section/paragraph/page. `RiskLevel` is `routine`, `sensitive`, `high`, or `emergency`, and changes available workflow actions.

## Lifecycle and State Ownership
```mermaid
stateDiagram-v2
  [*] --> Open
  Open --> Intake
  Intake --> Researching
  Researching --> Planning
  Planning --> Drafting
  Drafting --> Review
  Review --> Closed
  Open --> Archived
  Intake --> Escalated
  Researching --> Escalated
  Planning --> Escalated
  Escalated --> Review
  Closed --> Archived
```

The Case orchestrator owns lifecycle state. ShieldAI owns policy/assurance findings but cannot mutate user facts. The citizen owns confirmation and export decisions. The legal corpus service owns Applicable Law versions; it cannot write into a Case except through a cited research result.

## Event and Command Semantics
Commands request intent: `create_case`, `record_fact`, `confirm_fact`, `attach_evidence`, `request_research`, `select_strategy`, `request_draft`, `approve_export`, `delete_case`. Events record outcomes: `fact_confirmed`, `evidence_quarantined`, `authority_retrieved`, `verification_failed`, `draft_approved`, `export_approved`, `consent_revoked`, `case_deleted`. Export approval is citizen-only and binds the approval to an export ID and artifact digest; changed bytes require a new approval. `delete_case` marks the aggregate terminal and emits an auditable deletion request; the repository performs cryptographic erasure and artifact removal. Commands are authorized, idempotent, schema-validated, and audited before state change.

## Decisions and Extensibility
The aggregate is Case, not Session, prompt, agent, or document. A Case may span sessions, but it does not own live session records; the session service references the Case by ID. A Case holds many legal goals and artifacts. Event sourcing is deliberately not required for the hackathon: transactional records plus append-only audit events yield simpler offline recovery. Future multi-user review, additional jurisdictions, and external connectors extend entities through versioned attributes and new event types; they do not bypass Case boundaries.
