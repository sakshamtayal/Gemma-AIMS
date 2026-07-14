# IMPLEMENTATION_PLAN_BlACKBOX.MD

This is a **documentation-only** plan used for the BLACKBOX execution workflow.

## Goals
1. Freeze the **canonical implementation plan** into a self-contained document.
2. Provide explicit **Phase gates**:
   - **Phase 1**: architecture-only review against `docs/`.
   - **Phase 2**: code execution starts with **only** `packages/domain`.
3. For Phase 2, enforce the implementation constraints required by the task prompt.

## Canonical Package Breakdown (from Architecture)
Target packages:

- `packages/domain`
- `packages/database`
- `packages/workflow`
- `packages/api`
- `packages/ai`
- `packages/rag`
- `packages/shieldai`
- `packages/ui`

(Architecture also indicates additional foundational packages in the canonical layout, such as `packages/contracts`, `packages/runtime`, `packages/testkit`, and `packages/packager`. This BLACKBOX plan references them as needed for dependency wiring and exit criteria.)

## Dependency Rules (Enforced)
- **`domain`**: standard library only.
- **`contracts`**: depends on `domain`; defines ports/envelopes/messages.
- **`database`**: depends on `domain`, `contracts`.
- **`workflow`**: depends on `domain`, `contracts`.
- **`rag`**: depends on `domain`, `contracts`.
- **`shieldai`**: depends on `domain`, `contracts`.
- **`ai`**: depends on `domain`, `contracts`.
- **`api`**: depends on `contracts`, `workflow`.
- **`ui`**: depends on generated API contract artifacts only (no Python domain/runtime imports).
- **`runtime`**: composition root; wires adapters; depends on production packages.
- **`packager`**: release assembly; depends on runtime manifests.
- **`testkit`**: fixtures/fakes; depends on `domain`, `contracts` (test-only access to other packages).

## Interfaces / Stable Contracts
Interfaces must live in `packages/contracts` and represent:
- `CaseCommand` / `CaseEvent`
- `CaseRepository`
- `ArtifactStore`
- `CorpusRepository`
- `ResearchRequest` / `AuthorityBundle`
- `PolicyDecision` / `VerificationFinding`
- `AIWorkRequest` / `AIProposal`
- `CapabilityRequest` / `ToolReceipt`
- `CaseView`

Rules:
- No raw prompt as a primary contract.
- No arbitrary URL/command/filesystem/SQL injection via interfaces.

## Milestones & Implementation Order
### Milestone 0 — Engineering Foundation
Packages: `domain`, `contracts`, `testkit` foundation, skeletons.

Exit criteria:
- Domain and contract definitions of done satisfied.
- Import-boundary enforcement in place.

### Milestone 1 — Durable Offline Case Core
Packages: `database`, `workflow`, minimal `runtime`, minimal `api`, test fixtures.

Exit criteria:
- Local Case lifecycle durable (create/resume/correct/archive/export/delete).
- Deterministic non-AI workflow guards.

### Milestone 2 — Case Workspace Vertical Slice
Packages: `ui`, API stabilization, workflow integration.

Exit criteria:
- Accessible UI renders server-authoritative `CaseView`.
- Restart recovery works.

### Milestone 3 — Evidence-Backed Legal Research
Packages: `rag`, corpus tooling, deterministic citation checks.

Exit criteria:
- Signed corpus activation.
- Exact citation lookup + filtering.

### Milestone 4 — Guarded Gemma Assistance
Packages: `ai`, expanded `shieldai`.

Exit criteria:
- Model isolation.
- Typed proposals only; no durable side effects from AI.

### Milestone 5 — Drafts, Trust, MVP Release Candidate
Packages: templates/policies/workflows packs, `packager`, `testkit` evaluation.

Exit criteria:
- Release gates pass; zero-egress enforced.

### Milestone 6 — Post-MVP Domain Packs
Packages: additional packs + operational tooling.

Exit criteria:
- Each pack meets the same source/fixture/policy/accessibility criteria.

## Phase Gates (BLACKBOX Execution Workflow)

### Phase 1 — Claude-Only Architecture Review (No Code)
Input:
- The finalized implementation plan document (this repository’s plan).
- The canonical architecture documents in `docs/`.

Action:
- Review only: are we building in correct order and respecting trust boundaries/dependencies?

Output:
- Architecture review notes only.

### Phase 2 — Cline Execution: Domain Package Only (No SQLite/Gemma/UI/RAG)
Start only one package:

- `packages/domain`

Inside `packages/domain`, implement exactly the following domain constructs:
- Case
- Fact
- Evidence
- LegalIssue
- ApplicableLaw
- Citation
- Strategy
- Draft
- Timeline
- TrustReport

Explicit exclusions for Phase 2:
- **No SQLite**
- **No Gemma**
- **No UI**
- **No RAG**
- Nothing else beyond the required domain constructs and their invariants/value objects.

Phase 2 exit criteria:
- Domain invariants match `docs/DOMAIN_MODEL.md`.
- Deterministic rejection of invalid transitions and invalid consent/scope.
- Domain tests pass and do not require external systems.

## Definition of Done (Doc Fidelity)
This plan is considered “done” when:
- It matches the canonical architecture docs under `docs/`.
- It clearly constrains Phase 2 to `packages/domain` only.
- It includes per-package milestones and interfaces/dependency constraints.
- It remains documentation-only (no code changes in this commit/step).

