# NyayaBot System Architecture

## Executive Summary
NyayaBot is a local modular monolith with isolated workers. The Case orchestrator is the transactional runtime for the `Case` aggregate in `DOMAIN_MODEL.md`; Gemma generates constrained proposals; RAG supplies authority; ShieldAI permits, verifies, and explains. This is deliberately simpler than a distributed agent platform while retaining service boundaries for institutional evolution.

## Architectural Decisions
| Decision | Rationale | Rejected alternative |
|---|---|---|
| modular monolith + local workers | offline installation, debugging, and Case transactions remain tractable | microservices on a citizen device |
| Case orchestrator owns state | durable, auditable workflow transitions | prompt/chat history as state |
| local REST + WebSocket | explicit command/query semantics and progress | direct UI-to-model coupling |
| SQLite + encrypted objects + indexes | reliable local transactional core | vector DB as system of record |
| optional connected adapters | preserve zero-egress default | silent cloud fallback |

## Runtime Topology
```mermaid
flowchart TB
  UI[Case workspace] --> GW[Loopback API gateway]
  GW --> SS[Session/consent service]
  SS --> CO[Case orchestrator]
  CO --> DB[(Case SQLite)]
  CO --> ES[Encrypted evidence/artifact store]
  CO --> AI[Gemma runtime adapter]
  CO --> RG[Research service]
  RG --> KB[Signed corpus, FTS, vector index, graph]
  CO --> SH[ShieldAI assurance service]
  CO --> TB[Capability tool broker]
  ES --> PS[Sandboxed parser worker]
  CO --> AL[Redacted audit ledger]
```

## Module Contracts
The UI renders a structured Case view and sends Case commands. The gateway validates origin/session/version. The orchestrator serializes Case transitions, durable jobs, retries, cancellations, and idempotency. The AI adapter has no ambient network/filesystem/database privileges. Research returns authority bundles and gaps, never strategy. ShieldAI returns findings and policy outcomes, never fact mutations. The tool broker invokes only registered capabilities with scoped tokens and receipts.

## Runtime Sequence
```mermaid
sequenceDiagram
  participant U as UI
  participant G as Gateway
  participant O as Orchestrator
  participant D as Case store
  participant M as Gemma
  participant S as ShieldAI
  U->>G: Case command + session + revision
  G->>O: authorize and validate
  O->>D: checkpoint command
  O->>M: bounded task context
  M-->>O: typed proposal
  O->>S: validate transition/output
  S-->>O: finding and policy decision
  O->>D: commit event/artifact provenance
  O-->>U: Case view and next allowed actions
```

## Scalability and Failure Model
On a device, scale means bounded memory, disk, latency, and restart recovery. Use process isolation for inference and document parsing, resource budgets for every job, and cancellation/idempotency for any operation. For institutions, independently scale corpus ingestion, reviewer queue, and connector broker only after their contracts prove stable. Never shard a single Case across services in the initial architecture.

## Risks and Extensibility
The primary risk is low-resource hardware. Tiered capability profiles and graceful local degradation are mandatory. A multi-tenant institutional deployment adds a server-hosted implementation of the same Case repository and authorization interface; it must not redefine domain semantics or require a consumer installation to become cloud dependent.

