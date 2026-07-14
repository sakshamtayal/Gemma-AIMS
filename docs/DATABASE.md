# NyayaBot Data Architecture

## Executive Summary
SQLite is the encrypted transactional repository for the `Case` aggregate in `DOMAIN_MODEL.md`. Encrypted content-addressed storage holds Evidence and artifacts; separate signed public-corpus indexes provide retrieval. Vectors, prompts, and UI state are not systems of record.

## Storage Model
```mermaid
flowchart TB
  C[Case repository: SQLite] --> F[Facts, Issues, Strategy, Timeline]
  C --> W[Workflow, Sessions, Consent, Audit]
  O[Encrypted object store] --> E[Evidence originals/derivatives]
  O --> A[Drafts/exports/Trust Reports]
  K[Read-only public corpus store] --> X[FTS/vector/graph indexes]
```

## Logical Schema
| Repository | Entities | Rules |
|---|---|---|
| Case database | cases, goals, facts, issues, strategies, timelines, drafts, trust_reports | foreign-keyed to Case; optimistic revision; transactions |
| Evidence/artifact store | Evidence bytes, parser derivatives, Draft/Trust Report renderings | encrypted; hash-addressed; Case access/retention inheritance |
| Session/consent | sessions, grants, device actor, anti-replay state | expires/revokes independently of Case data |
| Audit | audit_events, tool_receipts, verification findings | append-only/redacted; version bundle required |
| Corpus | authority versions, anchors, treatment relations, indexes | signed/read-only at runtime |

## Case Persistence Rules
Facts require provenance and status. A correction creates a new Fact version/supersession record; it never silently rewrites historical inputs. A Strategy/Draft/Trust Report records the exact Fact, authority, workflow, policy, model, and template versions used. Evidence derivations retain parent hashes. Every transaction that changes a Case writes a redacted Audit Event and advances Case revision.

## Encryption, Lifecycle, and Recovery
Use per-Case data encryption keys wrapped by a device/user root held in platform keystore where available. Separate keys protect connector secrets. Encrypt database fields, object blobs, private evidence indexes, exports, backups, and snapshots. Deletion removes records, blobs, derivatives, embeddings, wrapped keys, and scheduled backup references under the disclosed retention policy. SQLite WAL plus transactional checkpoints enables offline crash recovery; idempotency keys prevent repeated side effects after restart.

```mermaid
sequenceDiagram
  participant O as Orchestrator
  participant D as SQLite
  participant B as Blob store
  participant A as Audit
  O->>D: begin Case transition
  O->>B: persist encrypted artifact
  O->>D: link hash and version bundle
  O->>A: append redacted event
  D-->>O: commit revision
```

## Trade-offs and Evolution
SQLite is chosen over PostgreSQL/pgvector and separate per-session databases because it is durable, inspectable, and deployable offline. It is replaced in institutional mode only behind the Case repository contract. Full-disk encryption alone is insufficient because it cannot enforce Case lifecycle or selective export. The residual risks are shared devices, compromised OS accounts, and backup deletion gaps; security tests must cover them.

