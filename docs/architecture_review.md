# Architecture Review: Implementation Plan vs. Canonical Architecture

## Verdict

> [!TIP]
> **The build order is correct.** The implementation plan faithfully respects the dependency topology, domain-first philosophy, and trust-boundary model defined across the architecture documents. There are a few sequencing tensions worth discussing but no structural misalignments.

---

## 1. What the Plan Gets Right

### Domain-first is the architecture's core constraint — and the plan honors it

[VISION.md](docs/VISION.md) establishes "Case over conversation" as the first product principle. [DOMAIN_MODEL.md](docs/DOMAIN_MODEL.md) is declared the *normative* vocabulary — every other document consumes it.

The plan builds `domain` → `contracts` → `database` → `workflow` before touching RAG, AI, or UI. This is the only sequence that prevents the most expensive failure mode the plan itself names: *"retrofitting durable Case semantics into a prompt-driven prototype."*

**Assessment: ✅ Aligned.**

---

### AI is deliberately late — matching the architecture's bounded-worker model

[AI_ARCHITECTURE.md](docs/AI_ARCHITECTURE.md) says *"Gemma is NyayaBot's reasoning engine, not its architecture"* and defines workers that receive bounded projections and return typed proposals. The plan places `ai` at position 7 of 12, after workflow, RAG, and ShieldAI deterministic gates all exist.

[SYSTEM_ARCHITECTURE.md](docs/SYSTEM_ARCHITECTURE.md) confirms the orchestrator serializes all Case transitions — Gemma only proposes. Building workflow-with-fakes first means the orchestrator *works* before the model exists, which is exactly what the architecture demands.

**Assessment: ✅ Aligned.**

---

### ShieldAI before AI — matches the trust-boundary model

[SHIELDAI.md](docs/SHIELDAI.md) requires gates *"at every trust boundary"* and states deny-by-default for capabilities. The plan starts ShieldAI deterministic controls (M4a, position 6) *before* Gemma integration (position 7). This means injection, PII, scope, and citation gates exist before any model output flows through the system.

**Assessment: ✅ Aligned.**

---

### RAG as an evidence supply chain, not a search feature

[RAG_ARCHITECTURE.md](docs/RAG_ARCHITECTURE.md) defines RAG as a *"signed, versioned evidence supply chain."* The plan builds RAG (position 5, Milestone 3) after database but before AI, with FTS5 first and embeddings as a progressive enhancement. This matches the architecture's hybrid retrieval model and ensures citation anchors exist independently of any model.

**Assessment: ✅ Aligned.**

---

### UI depends only on API contract artifacts — never on Python internals

[UI_ARCHITECTURE.md](docs/UI_ARCHITECTURE.md) says the UI renders a *"structured Case view"* from the server-authoritative `CaseView`. The plan correctly places UI at position 9 with a dependency only on *"generated API contract artifacts."* The dependency table explicitly states: *"Must not depend on: Python domain/runtime implementation."*

**Assessment: ✅ Aligned.**

---

### Milestone boundaries match the Roadmap's phase structure

| [ROADMAP.md](docs/ROADMAP.md) Phase | Plan Milestone |
|---|---|
| Foundations | M0 (domain, contracts, testkit) |
| Phase 1: MVP | M1–M5 (core → release candidate) |
| Phase 2: Reliable Domain Packs | M6 (post-MVP packs) |
| Phase 3: Connected | Not in plan (correctly deferred) |

**Assessment: ✅ Aligned.**

---

## 2. Sequencing Tensions

These are not errors — they are trade-offs worth calling out.

### 2a. Database and Workflow are parallel in the Gantt, but sequential in the package order

The plan says database is 3rd and workflow is 4th, but the Gantt chart shows `m1a` (database) and `m1b` (workflow) starting simultaneously after `m0a`.

This is **actually fine** because the dependency table says workflow depends on `domain` + `contracts` (not on database). Workflow consumes repository *ports*, not the SQLite adapter. The two can be built in parallel as long as contracts are stable first.

> [!NOTE]
> The text says "third" and "fourth" but the Gantt says parallel. Both are architecturally valid. The text ordering reflects integration order (you need the adapter to do end-to-end tests), while the Gantt reflects development parallelism. Consider adding a note to resolve the apparent contradiction.

---

### 2b. RAG starts after database (Gantt), but the plan says RAG is 5th and database is 3rd

The Gantt shows `m3` (RAG) starting `after m1a` (database), which is correct — RAG needs the corpus repository adapter. But the text orders them as positions 3 and 5 with workflow (4) in between.

This is **fine** in practice because RAG's dependency is on `domain` + `contracts` (not workflow), so it *can* start alongside workflow. The Gantt captures the true parallelism better than the linear numbering.

> [!NOTE]
> The linear numbering (3rd, 4th, 5th…) reads as a strict sequence but the Gantt and dependency table both show more parallelism is possible. The numbering is more of an "integration priority" than a "start date" — worth clarifying.

---

### 2c. ShieldAI deterministic controls start after workflow — but the architecture wants gates everywhere

[SHIELDAI.md](docs/SHIELDAI.md) says gates apply at *"every trust boundary"* including input, plan, retrieval, tool, and output. The plan starts ShieldAI deterministic controls at M4a (after workflow at M1b).

This means **Milestone 1's workflow operates without ShieldAI gates.** The plan mitigates this by saying M1 is deterministic-only (no AI), so the gates that matter most (AI output verification) don't apply yet. But input validation (scope checks, PII on user-supplied Evidence) architecturally belongs earlier.

> [!WARNING]
> Consider pulling basic input-scope and PII-classification gates into M1 as part of the workflow guards rather than deferring all ShieldAI to M4a. The architecture says *"deny-by-default applies to capabilities and external actions"* — that principle should be active from the first Case intake, even without AI.

---

### 2d. Minimal API/runtime in M1 vs. full API at position 8

The plan acknowledges this: *"A minimal API may be introduced earlier for workflow integration tests, but public surface stabilization occurs after workflow contracts."* This is architecturally sound — [API.md](docs/API.md) defines the API as a transport for Case commands, and you need workflow commands to exist before stabilizing their transport.

> [!NOTE]
> The dual appearance (minimal in M1, full at position 8) is correct but could confuse implementers. Consider naming the M1 version explicitly (e.g., "test harness API") to distinguish it from the public API surface.

---

### 2e. Testkit is described as "growing alongside" but positioned 12th

The plan correctly states testkit *"begins with domain and grows alongside every package; it is not a final phase."* But it's listed as package 5.12, after packager. The actual Milestone 0 description includes testkit foundation.

**Assessment: ✅ Correct in practice** — the numbering is organizational, not chronological. But it could mislead someone reading the package list as a build sequence.

---

## 3. Architecture Gaps the Plan Doesn't Introduce (Good)

The plan avoids several traps that would violate the architecture:

| Anti-pattern | Architecture prohibition | Plan avoids it? |
|---|---|---|
| Building UI first | VISION: "Case over conversation" | ✅ UI is M2, position 9 |
| AI defines behavior | AI_ARCH: "reasoning engine, not architecture" | ✅ AI is position 7, after workflow |
| Cloud fallback | SYSTEM_ARCH: "zero-egress default" | ✅ Explicit guardrail in §8 |
| Prompt as state | SYSTEM_ARCH: "Case orchestrator owns state" | ✅ SQLite + events, not chat history |
| Generic agent framework | PRODUCT: explicit non-goal | ✅ Deferred in §8 |
| Vector DB as system of record | DATABASE: "SQLite is the transactional repository" | ✅ FTS5 first, vectors behind port |

---

## 4. Deployment & Security Alignment

[DEPLOYMENT.md](docs/DEPLOYMENT.md) requires signed offline bundles with atomic activation and rollback. The plan places `packager` at position 11 (M5), which is the release candidate milestone. This is correct — you can't package what doesn't exist yet, and the packager depends on runtime manifests.

[SECURITY.md](docs/SECURITY.md) requires per-Case encryption, parser sandboxing, loopback-only binding, and redacted audit. These controls are distributed across:
- Database (M1): encryption, audit events
- Workflow (M1): idempotency, session scope
- ShieldAI (M4a): injection, PII, tool authorization
- API (M2/M5): loopback binding, origin checks
- Runtime (M5): process isolation, egress verification

**Assessment: ✅ Aligned.** Security isn't a single phase — it's correctly woven through multiple milestones.

---

## 5. Summary of Recommendations

| # | Finding | Severity | Suggestion |
|---|---|---|---|
| 1 | Text says "3rd, 4th, 5th…" but Gantt shows parallelism | Low | Add a note clarifying the numbering is integration priority, not start order |
| 2 | ShieldAI deferred entirely to M4a | Medium | Pull input-scope and PII gates into M1 workflow guards |
| 3 | Minimal API in M1 vs. full API at position 8 | Low | Name the M1 API explicitly as a test/integration harness |
| 4 | Testkit listed as 5.12 but grows from M0 | Low | Consider moving it earlier in the list or adding a cross-reference |

---

## Final Assessment

> [!IMPORTANT]
> **The build order is architecturally sound.** The plan builds the Case domain first, defers AI until deterministic workflow exists, places trust gates before model integration, and keeps the UI as a consumer of stable API contracts. The critical path — domain → durable Case → corpus/citations → bounded AI → release gating — faithfully follows the dependency topology across all 15 architecture documents.
>
> The four recommendations above are refinements, not corrections. None of them represent a violation of the architecture's constraints.
