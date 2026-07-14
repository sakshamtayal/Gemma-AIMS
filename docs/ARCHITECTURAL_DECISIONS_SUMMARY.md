# NyayaBot — Key Architectural Decisions Summary

**Source documents:** `VISION.md`, `PRODUCT.md`, `DOMAIN_MODEL.md`, `SYSTEM_ARCHITECTURE.md`, `DATABASE.md`
**Synthesized with:** Deep technical analysis of `packages/domain/` source code
**Date:** 2025

---

## 1. docs/ Directory Inventory

The `docs/` directory contains 15 Markdown files covering the full product and system specification:

| File | Size | Purpose |
|---|---|---|
| `VISION.md` | 3.6 KB | Mission, philosophy, non-goals, strategic decisions |
| `PRODUCT.md` | 3.3 KB | Product capabilities, personas, boundaries |
| `DOMAIN_MODEL.md` | 5.1 KB | Normative entity model, lifecycle, command/event semantics |
| `SYSTEM_ARCHITECTURE.md` | 3.5 KB | Runtime topology, module contracts, scalability |
| `DATABASE.md` | 3.1 KB | Storage model, schema, encryption, recovery |
| `AI_ARCHITECTURE.md` | 3.6 KB | Gemma runtime adapter, constrained generation |
| `RAG_ARCHITECTURE.md` | 3.2 KB | Offline retrieval, citation, vector index |
| `SHIELDAI.md` | 3.2 KB | Safety/policy assurance service |
| `SECURITY.md` | 3.0 KB | Threat model, encryption, consent enforcement |
| `UI_ARCHITECTURE.md` | 2.9 KB | Case workspace UI, command/query patterns |
| `API.md` | 2.6 KB | Local REST + WebSocket interface |
| `USER_FLOW.md` | 3.0 KB | Citizen interaction sequences |
| `TESTING.md` | 2.8 KB | Test strategy, invariants, coverage |
| `DEPLOYMENT.md` | 2.5 KB | Offline installation, packaging |
| `ROADMAP.md` | 3.0 KB | Evolution, jurisdiction packs, institutional mode |

---

## 2. Core Architectural Decisions

### 2.1. Case as Aggregate Root and Authorization Boundary

**Decision:** The `Case` entity is the single aggregate root. All state mutations flow through validated commands; all outcomes are recorded as immutable events. The Case — not the session, prompt, agent, or document — is the durable object.

**Rationale (VISION.md §Product Philosophy, DOMAIN_MODEL.md §Design Rules):**
- "Case over conversation" — messages are inputs to the Case, not the product model.
- A Case spans sessions and holds many goals/artifacts, providing continuity.
- The Case is the authorization boundary: consent, access scope, and retention are all Case-scoped.

**Rejected alternatives:** Prompt/chat history as state; session-centric model; document-centric model.

**Implementation status:** ✅ Correctly implemented. `Case` entity (`entities.py`) enforces optimistic concurrency via `validate_revision_for_action()`, strict state transitions via `CaseLifecycle`, and append-only audit events.

---

### 2.2. Offline-First, Local-by-Default

**Decision:** Inference, retrieval, evidence processing, and storage do not require network egress. The system works fully offline after installation.

**Rationale (VISION.md §Product Philosophy, SYSTEM_ARCHITECTURE.md §Architectural Decisions):**
- Privacy: citizens can ask for legal help without surrendering data.
- Accessibility: no internet prerequisite for the core workflow.
- Auditability: all processing is local and inspectable.

**Rejected alternatives:** Cloud-first assistant; silent cloud fallback; microservices on a citizen device.

**Implementation status:** ⚠️ Partially realized. The domain layer is in-memory only — no local persistence (SQLite repository) has been implemented yet.

---

### 2.3. Modular Monolith with Local Workers

**Decision:** NyayaBot is a local modular monolith with isolated workers. The Case orchestrator is the transactional runtime; Gemma generates constrained proposals; RAG supplies authority; ShieldAI permits, verifies, and explains.

**Rationale (SYSTEM_ARCHITECTURE.md §Executive Summary):**
- Offline installation, debugging, and Case transactions remain tractable.
- Service boundaries are preserved for future institutional evolution.
- Deliberately simpler than a distributed agent platform.

**Rejected alternatives:** Microservices on a citizen device; direct UI-to-model coupling.

**Module contracts:**
| Module | Can do | Cannot do |
|---|---|---|
| Case Orchestrator | Serialize Case transitions, durable jobs, retries | Bypass Case boundaries |
| AI Adapter (Gemma) | Generate typed proposals from bounded context | Have ambient network/filesystem/database privileges |
| Research Service | Return authority bundles and gaps | Return strategy; write into a Case |
| ShieldAI | Return findings and policy decisions | Mutate user facts |
| Tool Broker | Invoke registered capabilities with scoped tokens | Grant unregistered capabilities |

---

### 2.4. Evidence Over Eloquence — Provenance as First-Class

**Decision:** Every `Fact`, `Evidence`, and `AuditEvent` carries a `Provenance` value object and a `VersionBundle`. Legal propositions must be linked to verified authority, confirmed facts, or clearly labelled assumptions.

**Rationale (VISION.md §Product Philosophy, DOMAIN_MODEL.md §Shared Value Objects):**
- Eliminates hidden factual invention.
- Ensures complete traceability — critical for legal applications.
- `Provenance` identifies source: user assertion, user confirmation, document extraction, deterministic calculation, authority source, or model proposal.
- `VersionBundle` captures application, workflow, policy, model, corpus, template, and verifier versions.

**Implementation status:** ✅ Correctly implemented in `value_objects.py`. `Provenance` and `VersionBundle` are frozen dataclasses with validation.

---

### 2.5. SQLite as Transactional Core; Encrypted Object Store for Artifacts

**Decision:** SQLite is the encrypted transactional repository for the Case aggregate. Encrypted content-addressed storage holds Evidence and artifacts. Separate signed public-corpus indexes provide retrieval. Vectors, prompts, and UI state are not systems of record.

**Rationale (DATABASE.md §Trade-offs):**
- SQLite is durable, inspectable, and deployable offline.
- Per-Case data encryption keys wrapped by a device/user root in platform keystore.
- SQLite WAL plus transactional checkpoints enables offline crash recovery.
- Idempotency keys prevent repeated side effects after restart.

**Rejected alternatives:** PostgreSQL/pgvector; separate per-session databases; vector DB as system of record; full-disk encryption alone (insufficient — cannot enforce Case lifecycle or selective export).

**Implementation status:** ❌ Not implemented. No repository interface or SQLite implementation exists. This is a **CRITICAL** gap.

---

### 2.6. Strict State Machine Enforcement

**Decision:** The Case lifecycle follows a validated state machine: `Open → Intake → Researching → Planning → Drafting → Review → Closed`, with branches to `Archived` and `Escalated`.

**Rationale (DOMAIN_MODEL.md §Lifecycle, SYSTEM_ARCHITECTURE.md):**
- Prevents illegal state transitions.
- The Case orchestrator owns lifecycle state.
- ShieldAI owns policy/assurance findings but cannot mutate user facts.
- The citizen owns confirmation and export decisions.

**Implementation status:** ✅ Correctly implemented. `CaseLifecycle` class defines allowed transitions; `Case.transition_to()` enforces them. Test suite validates all paths.

---

### 2.7. Granular Consent and Session Model

**Decision:** `ConsentGrant` specifies purpose, data classes, destination, expiry, and revocation. `Session` is a time-bounded authenticated interaction context with actor, Case scope, consent, expiry, and anti-replay state.

**Rationale (DOMAIN_MODEL.md §Core Entities, PRODUCT.md §Product Boundaries):**
- The UI must never imply a professional-client relationship or conceal what data will leave the device.
- Trusted supporters can assist without appropriating a case via explicitly granted, scoped access.
- Consent expires/revokes independently of Case data.

**Implementation status:** ✅ Correctly implemented. `ConsentGrant` is a validated frozen dataclass. `Session.check_valid_and_consent()` enforces granular permissions. Test suite thoroughly validates.

---

### 2.8. Evidence Quarantine and Safety Guardrails

**Decision:** Evidence with a `quarantined` parser state is rejected. ShieldAI provides a read-only safety/policy assurance layer.

**Rationale (SYSTEM_ARCHITECTURE.md §Module Contracts, DOMAIN_MODEL.md):**
- Prevents potentially malicious files from entering the system.
- Sandboxed parser worker isolates document parsing.
- ShieldAI returns findings and policy outcomes, never fact mutations.

**Implementation status:** ✅ Quarantine logic implemented in `Case.attach_evidence()`. ❌ ShieldAI service itself is completely unimplemented — a **HIGH** risk gap.

---

### 2.9. Agency Over Automation — No Autonomous External Actions

**Decision:** NyayaBot researches, organizes, explains, and drafts; the citizen chooses and performs consequential actions. The system does not sign, send, file, or represent.

**Rationale (VISION.md §Non-Goals, PRODUCT.md §What It Is and Is Not):**
- No autonomous external actions, payments, signatures, communications, or filings.
- No case-outcome prediction, legal guarantees, or final legal determinations.
- No training on Case data or central collection of legal narratives by default.

**Implementation status:** ✅ Architecturally enforced by design — no external action capabilities exist in the domain model.

---

### 2.10. Honest Uncertainty as a First-Class Outcome

**Decision:** Incomplete facts, outdated corpus releases, source conflicts, and jurisdiction gaps are outcomes, not hidden defects. The Trust Report exposes coverage, freshness, fact completeness, privacy, risk, and limitations.

**Rationale (VISION.md §Product Philosophy, PRODUCT.md §Unsupported Capabilities):**
- For unsupported jurisdictions/domains, NyayaBot records the limitation in the Case and directs the user to qualified assistance.
- Coverage must grow by reviewed jurisdiction and domain packs, not by unqualified national claims.

**Implementation status:** ✅ `TrustReport` entity and `RiskLevel` value object are defined. ❌ No logic exists to generate Trust Reports — depends on the unimplemented ShieldAI service.

---

## 3. Implementation Gap Summary

The architecture is well-specified in documentation and the domain layer is solid, but several critical infrastructure layers are missing:

| Priority | Gap | Status | Impact |
|---|---|---|---|
| **CRITICAL** | Repository/Persistence layer (SQLite) | ❌ Missing | System is in-memory only; no durability |
| **CRITICAL** | Command Handler layer | ❌ Missing | No orchestration between commands and entities |
| **CRITICAL** | Evidence duplication check bug (`entities.py:312`) | ❌ Bug | Runtime crash — undefined variable `existing` |
| **HIGH** | Event Bus & Event Handlers | ❌ Missing | No side-effect management; audit trail not persisted |
| **HIGH** | ShieldAI safety service | ❌ Missing | No risk assessment or Trust Report generation |
| **HIGH** | RAG/Citation engine | ❌ Missing | No offline legal corpus retrieval |
| **HIGH** | EvidenceCertification validation | ❌ Missing | `__post_init__` not implemented; tests will fail |
| **MEDIUM** | Timezone validation too restrictive | ⚠️ Hardcoded | Should use `zoneinfo` for full IANA support |
| **MEDIUM** | `__init__.py` exports incomplete | ⚠️ Partial | Verbose, error-prone imports |
| **LOW** | Misleading error message in `correct_fact` | ⚠️ Cosmetic | Says "active status" for deleted/corrected facts |

---

## 4. Key Takeaways

1. **The architecture is sound.** The DDD foundation — Case as aggregate root, provenance-first, optimistic concurrency, state machine enforcement, granular consent — is textbook and well-tested (392 lines of domain invariant tests).

2. **The vision is clear and well-bounded.** Non-goals are explicitly stated: no legal representation, no autonomous actions, no outcome prediction, no cloud dependency. This prevents scope creep and manages user expectations.

3. **The gap between documentation and implementation is significant.** The docs describe a complete system (orchestrator, ShieldAI, RAG, encrypted SQLite, event bus); the codebase contains only the domain layer. The missing layers represent the bulk of the engineering work.

4. **One critical runtime bug must be fixed immediately.** The evidence duplication check in `entities.py` line 312 uses an undefined variable (`existing` instead of `_`), which will crash any evidence attachment operation.

5. **The path forward is well-defined.** The documentation already specifies the contracts for every missing component. Implementation can proceed layer by layer: persistence → command handlers → event bus → ShieldAI → RAG, with each layer's interface already documented.

---

*This document was synthesized from `VISION.md`, `PRODUCT.md`, `DOMAIN_MODEL.md`, `SYSTEM_ARCHITECTURE.md`, `DATABASE.md`, and a deep technical analysis of the `packages/domain/` source code.*