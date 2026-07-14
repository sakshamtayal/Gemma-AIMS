# NyayaBot Architecture Roadmap

## Executive Summary
NyayaBot earns autonomy and breadth through evaluated Case workflows, not model capability claims. Every phase extends the same `DOMAIN_MODEL.md` Case aggregate, signed packs, and assurance controls; no phase permits a bypass of consent, authority provenance, or user review.

```mermaid
flowchart LR
  P0[Foundations] --> P1[Phase 1: MVP]
  P1 --> P2[Phase 2: reliable domain packs]
  P2 --> P3[Phase 3: controlled connections]
  P3 --> P4[Future: institutional ecosystem]
```

## Foundations
Establish supported legal-domain/jurisdiction boundaries, legal editorial policy, source registry, Case schemas, workflow definitions, consent/privacy policy, threat model, signed release process, device support matrix, evaluation fixtures, and accountable owners for legal, security, privacy, and ML release decisions. No public claim of legal support precedes these controls.

## Phase 1: MVP
Deliver a local Case workspace for a small explicitly named set of processes: User Goal, confirmed Facts, local Evidence inventory, approved primary-source corpus, hybrid/lexical retrieval appropriate to tier, cited Strategy/Timeline, constrained Drafts, Trust Report, local encryption/export/deletion, and emergency/escalation routes. Exclude external writes, unbounded web research, generic “all Indian law,” and implicit cloud inference.

## Phase 2: Reliable Domain Packs
Add reviewed templates, document-parser sandbox, state/procedure packs, amendment/treatment graph, multilingual quality evaluation, corpus deltas, legal-aid review workflow, and stronger performance profiles. New packs require source coverage, gold Case fixtures, escalation policy, accessibility review, and release results before activation.

## Phase 3: Controlled Connected Capabilities
Add opt-in official-source reads, referral integrations, remote expert review, and institutional administration. Each capability gets a separate threat model, typed contract, destination consent, least-data mapping, failure mode, and receipt. External write remains exceptional and requires separate product, legal, security, and user approval.

## Future Vision and Trade-offs
Build a federated open ecosystem of reviewed jurisdiction/language packs, reproducible authority releases, transparent benchmarks, portable Case exports, and deployable consumer/on-premises editions. A cloud-first MVP and generic multi-agent platform are rejected because they weaken offline privacy and delay stable domain contracts. The primary risks remain legal editorial capacity, multilingual quality, hardware diversity, and regulatory change; phase gates make those explicit release constraints.

```mermaid
sequenceDiagram
  participant E as Engineering
  participant V as Evaluation
  participant G as Legal/security governance
  participant R as Release registry
  E->>V: submit domain/pack capability
  V->>G: test evidence and sampled artifacts
  G-->>R: approve, reject, or narrow scope
  R-->>E: signed release decision
```

