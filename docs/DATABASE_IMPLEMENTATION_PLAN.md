# Database Implementation Plan

**Milestone:** 1A - database contract review  
**Status:** Required before `packages/database` implementation  
**Authority:** This document refines [DATABASE.md](docs/DATABASE.md) and [DOMAIN_MODEL.md](docs/DOMAIN_MODEL.md). Where the earlier `IMPLEMENTATION_PLAN.md` database section conflicts, this document wins.

## Executive Summary

NyayaBot persists a `Case` as one transactional aggregate. The database layer exposes `CaseRepository`, not public repositories for Facts, Evidence, Drafts, or other Case children. A successful Case command commits its aggregate snapshot, child projections, domain events, redacted audit event, and idempotency record in one SQLCipher transaction guarded by database compare-and-swap (CAS).

SQLite is the private transactional store. Encrypted content-addressed files hold evidence and rendered artifacts. The legal corpus is a separate signed, read-only SQLite/index bundle. This is a modular-monolith persistence design: simple enough for an offline device, with contracts that can later receive an institutional implementation without redefining Case semantics.

## Goals

- Make the `Case` aggregate in [DOMAIN_MODEL.md](docs/DOMAIN_MODEL.md) the only public private-data aggregate repository.
- Preserve atomicity, optimistic concurrency, idempotency, provenance, and auditability for every Case command.
- Keep private Case data, session/consent state, evidence bytes, and public legal corpus in distinct stores and trust domains.
- Make deletion, export approval, recovery, migrations, and offline operation explicit before schema code exists.
- Keep database adapters independent of AI, RAG, ShieldAI, API, and UI packages.

## Non-Goals

- Event sourcing or event replay as the system of record. Normalized Case state remains authoritative; events are immutable history and integration evidence.
- Public `FactRepository`, `EvidenceRepository`, `DraftRepository`, or `AuditRepository` APIs.
- A generic ORM model exposed outside `packages/database`.
- A server database, cloud synchronization, or cross-device merge in the MVP.

## Decisions

| Decision | Rationale | Rejected alternative |
|---|---|---|
| `CaseRepository` is the Case-data public API | preserves aggregate invariants and a single transaction boundary | public child repositories that permit partial saves |
| `SessionRepository` is separate | sessions and consent expire/revoke independently and are not Case-owned state | embedding sessions in `Case` |
| `CorpusRepository` is separate and read-only | public authority data has a different release, trust, and write model | attaching corpus tables to the writable Case database |
| direct SQLite/SQLCipher mappers, internal only | makes CAS, migrations, encryption, and transaction scope inspectable | leaking ORM entities or adopting an ORM before a demonstrated need |
| normalized snapshots plus immutable events | supports queries/recovery without event-sourcing complexity | snapshots alone with no command history; full event sourcing |
| encrypted files for blobs | avoids SQLite BLOB growth, VACUUM cost, and document parser coupling | storing original evidence/rendered artifacts in SQLite |

## Repository Boundary

```mermaid
flowchart LR
  W[Workflow / API application service] --> CR[CaseRepository]
  W --> SR[SessionRepository]
  W --> COR[CorpusRepository]
  CR --> CS[(Encrypted Case SQLite)]
  CR --> BS[Encrypted blob store]
  SR --> SS[(Encrypted session SQLite)]
  COR --> KB[(Signed corpus SQLite + indexes)]
  CR -. internal mappers only .-> M[Case child mappers]
```

### Public Contracts

| Contract | Responsibility | Must not expose |
|---|---|---|
| `CaseRepository` | load a Case, atomically commit one mutated Case at an expected revision, return idempotent command result, coordinate blob references | direct CRUD for child entities; ORM rows; SQL connections |
| `SessionRepository` | create/validate/revoke sessions and Consent Grants scoped to a Case ID | Case mutation or access to private Case children |
| `CorpusRepository` | read verified authority bundles, source anchors, and corpus release metadata | any write method at runtime; private Case data |
| `ArtifactStore` | stage/read/delete encrypted evidence and rendered artifact bytes by opaque handle | Case authorization decisions or metadata mutation |

`SQLiteFactMapper`, `SQLiteEvidenceMapper`, `SQLiteDraftMapper`, and equivalent mappers may exist, but are private implementation helpers invoked only by `CaseRepository` within a transaction. No package outside `packages/database` imports them.

### Case Commit Contract

The application service loads a Case, performs one validated domain command, and asks `CaseRepository` to commit it with the **prior** expected revision and idempotency key. If persistence fails, the in-memory Case is discarded and reloaded; it is never treated as durable.

The commit must:

1. Begin one write transaction.
2. Resolve the idempotency key. A completed equivalent command returns its stored result without reapplying side effects.
3. Perform database CAS on the Case row using the prior revision.
4. Persist changed Case projections, delegation grants, and blob references.
5. Append newly emitted `case_events` and the corresponding redacted `audit_events` records.
6. Persist operation result metadata and commit.
7. On any error, roll back all database changes; staged blob files are cleaned up or remain unreachable for a recovery janitor.

The CAS predicate is equivalent to `UPDATE cases ... WHERE case_id = ? AND revision = ?`. A zero-row update becomes `CASE_REVISION_CONFLICT`; it is never repaired by a read-then-unconditional-write sequence.

## Store Topology and Trust Boundaries

| Store | Contents | Runtime access | Integrity and confidentiality |
|---|---|---|---|
| Case database | Case metadata/projections, domain events, audit events, idempotency, blob references | SQLCipher read/write through `CaseRepository` | per-Case envelope encryption; foreign keys; append-only audit trigger |
| Session database | Session, ConsentGrant, anti-replay, device actor state | SQLCipher read/write through `SessionRepository` | separate key hierarchy and retention from Case data |
| Blob store | evidence originals, parser derivatives, exports, rendered drafts/trust reports | `ArtifactStore` only | encrypted files; atomic staging; integrity digest; opaque keyed paths |
| Corpus bundle | authority releases, FTS/vector/graph indexes, source manifests | `CorpusRepository` read-only | signed manifest verification before open; read-only filesystem and connection |

## Migration V001 Logical Schema

V001 is a forward-only, transactional migration. It records both a migration identifier table and SQLite `user_version`; they must agree. Migration code must fail closed on a partially applied or unexpected version.

| Table/group | Required fields and constraints | Purpose |
|---|---|---|
| `schema_migrations` | version, checksum, applied_at | verifies ordered, tamper-evident migrations |
| `cases` | opaque case ID, owner reference, jurisdiction, language, retention state, lifecycle state, revision, deletion flag, timestamps, schema version | aggregate root and CAS row |
| Case projections | `user_goals`, `facts`, `legal_issues`, `applicable_laws`, `citations`, `strategies`, `timeline_events`, `drafts`, `trust_reports`, `delegation_grants` | foreign-keyed Case children; payloads/version references encrypted where sensitive |
| `evidence_metadata` | evidence ID, Case ID, integrity hash, parser/quarantine state, access scope, blob handle, derivation parent | metadata only; never original bytes |
| `artifact_refs` | artifact/export ID, Case ID, type, keyed content handle, ciphertext digest, lifecycle state | links staged/encrypted files to Case records |
| `case_events` | event ID unique, Case ID, Case revision, event type, schema version, timestamp, correlation ID, encrypted canonical payload, payload digest | immutable domain history, not replay source of truth |
| `audit_events` | audit ID unique, Case ID, action, actor reference, redacted policy result, version bundle, correlation ID, timestamp | redacted append-only execution ledger |
| `operations` | idempotency key unique in Case scope, command type, request digest, status, result revision, result reference, timestamps | exactly-once observable command behavior under retries |
| `blob_gc_queue` | opaque blob handle, reason, eligibility timestamp | crash-safe cleanup after failed staging/deletion |

Child tables use foreign keys to `cases`. Case deletion is a tombstone/event in the aggregate, then a repository workflow removes rows, blob references, wrapped Case keys, derived indexes, and backup references according to the published retention policy. It never performs a partial child deletion first.

## Events and Audit

`case_events` and `audit_events` are intentionally separate:

| Record | Payload | Mutability | Consumer |
|---|---|---|---|
| Case event | canonical encrypted domain outcome, including event schema/version | insert-only | Case history, support, recovery diagnostics |
| Audit event | redacted action/policy/version record | insert-only | accountability, security review, export receipts |

Neither table is the authoritative Case projection. V001 installs database protections that reject `UPDATE` and `DELETE` against `audit_events`; maintenance requires a separately versioned retention/archive process, never an application write path. Case events are also append-only after insert. Event IDs, audit IDs, and idempotency keys have unique indexes.

## Connection and Transaction Policy

Every private connection configures SQLCipher before querying encrypted tables, enables foreign keys, sets a bounded busy timeout, and uses WAL mode after confirming the chosen SQLCipher build supports it. Connections must also disable unsafe schema trust and enforce a transaction mode suitable for writes. The implementation records the effective cipher and SQLite versions at startup.

The corpus connection is opened with filesystem read-only permissions and SQLite read-only/query-only configuration. The runtime verifies the signed corpus manifest, release identity, and index hashes before opening it. Application convention alone is not a security control.

## Encryption and Blob Lifecycle

1. A device/user root key is obtained from the operating-system keystore; it is never a hard-coded password or stored as plaintext in SQLite.
2. Each Case receives a random data-encryption key. Only a wrapped form and key identifier are persisted.
3. Evidence and artifact bytes are encrypted before leaving process memory. Blob paths use opaque per-Case keyed identifiers to avoid cross-Case membership correlation; ciphertext integrity digests are verified on read.
4. Blob write uses stage, fsync/atomic rename, metadata commit, and cleanup recovery. Metadata never points to a partially written final artifact.
5. Export approval binds the exported artifact digest recorded by the frozen Case aggregate. Regenerated bytes require a new approval event.

## Implementation Order

1. Approve this plan and record any deviations as ADRs.
2. Create `packages/database` package skeleton, errors, and dependency-boundary test only.
3. Implement private connection factory/key-provider interfaces and startup pragma verification.
4. Implement migration runner and V001 schema, including append-only protections.
5. Implement `ArtifactStore` staging/recovery primitives.
6. Implement private mappers and `CaseRepository` load/atomic commit/CAS/idempotency.
7. Implement `SessionRepository` and `CorpusRepository` as separate contracts.
8. Add integration, crash-recovery, migration, and concurrency tests before API/workflow wiring.

## Definition of Done for Milestone 1A

- [ ] This document is accepted and referenced by `IMPLEMENTATION_PLAN.md`.
- [ ] No public child repository is specified or exported.
- [ ] CAS, idempotency, event/audit split, encryption, blob staging, deletion, and corpus read-only behavior have explicit owners.
- [ ] V001 table groups, constraints, and migration behavior are decided before SQL is written.
- [ ] Test scenarios below are accepted as database release gates.

## Database Release Gates

| Test | Required result |
|---|---|
| concurrent same-revision commits | exactly one succeeds; one returns revision conflict; no partial rows/events/audits |
| injected failure at every commit stage | transaction rollback; no reachable orphan artifact; recoverable staging cleanup |
| duplicate idempotency key | same stored result; no duplicate event/audit/blob |
| audit/event mutation attempt | database rejects it |
| corpus write attempt | connection/filesystem rejects it |
| missing/wrong key | private stores cannot be read |
| migration interruption/restart | database is recoverable or fails closed without mixed schema |
| Case deletion | all Case rows, blobs, derived indexes, wrapped key, and backup references are scheduled/removed as policy requires |
| export approval mismatch | an artifact digest differing from the approved digest cannot be released |

## Risks and Future Evolution

SQLCipher packaging and OS-keystore behavior differ by platform; the installer must validate both before declaring a device supported. SQLite serializes writers, which is correct for a single-device Case workload; institutional mode may replace implementations behind the same repository contracts, not shard a Case prematurely. Full cross-device synchronization, shared review, and retention archives require new conflict, consent, and key-management designs and are excluded from V001.
