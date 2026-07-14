# NyayaBot API Architecture

## Executive Summary
APIs operate on `DOMAIN_MODEL.md` entities and expose Case commands, queries, events, and registered capabilities. They do not expose a generic “prompt Gemma” endpoint. Local REST handles command/query lifecycles; WebSocket communicates durable operation events; internal contracts are versioned and typed.

## Interface Principles
Every request carries API version, Case ID where applicable, actor/session scope, consent context, expected Case revision, correlation ID, and idempotency key for commands. Every response returns Case revision, version bundle, provenance-aware resource references, policy notices, and typed errors.

| API group | Operations | Domain result |
|---|---|---|
| Case | create, view, archive, delete, export | Case lifecycle and projection |
| Fact/Evidence | record/confirm/correct, attach/quarantine | Fact/Evidence updates |
| Workflow | start, advance, cancel, status | allowed transition/job |
| Research | request authority bundle | Applicable Law/Citation bundle and gaps |
| Strategy/Draft | select option, request/review artifact | Strategy/Draft plus findings |
| Verification | evaluate artifact | Trust Report findings |
| Administration | stage/activate corpus/policy/model packs | signed release status |

## Tool Contracts and Errors
A tool contract contains registered capability ID/version, permitted action class (`local-read`, `local-write-reversible`, `external-read`, `external-write`), typed input, Case/consent scope, timeout, idempotency key, and receipt. No contract accepts arbitrary shell commands, URLs, SQL, file paths, or credentials from Gemma. Stable errors include `CONSENT_REQUIRED`, `CASE_REVISION_CONFLICT`, `POLICY_BLOCKED`, `UNSUPPORTED_SCOPE`, `EVIDENCE_QUARANTINED`, `CORPUS_STALE`, `VERIFICATION_FAILED`, `RESOURCE_LIMIT`, and `DEPENDENCY_UNAVAILABLE`.

```mermaid
sequenceDiagram
  participant U as UI
  participant A as API
  participant O as Orchestrator
  participant W as WebSocket
  U->>A: Case command + revision/idempotency key
  A->>O: validated authorized command
  O-->>A: operation accepted
  A-->>U: operation ID and current revision
  O->>W: workflow event stream
  W-->>U: structured Case updates
```

## Trade-offs and Evolution
REST/WebSocket is selected over GraphQL and a distributed event bus because domain commands, offline reconnection, and authorization are clearer. Events are notifications; SQLite Case state is authoritative. Remote institutional APIs must preserve local semantics and cannot turn internal model/inference calls into public unbounded endpoints.

