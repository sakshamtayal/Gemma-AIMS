# NyayaBot Testing and Evaluation Architecture

## Executive Summary
NyayaBot is released on evidence, not demo quality. Testing validates the Case workflow and every trust-critical entity defined in `DOMAIN_MODEL.md`: Fact fidelity, authority retrieval, Citation support, Strategy/Draft safety, Trust Report accuracy, privacy, security, and offline behavior.

## Test Pyramid and Release Gates
```mermaid
flowchart TB
  U[Unit: domain invariants and deterministic rules] --> I[Integration: repository, APIs, workers, packs]
  I --> W[Workflow: end-to-end Case fixtures]
  W --> E[Evaluation: legal experts, multilingual, adversarial]
  E --> R[Release gate: signed evidence and approval]
```

| Suite | Measures | Blocking condition |
|---|---|---|
| domain/workflow | legal Case transitions, idempotency, deletion | invariant or transition bypass |
| retrieval/citation | controlling-source recall, anchor/support, stale exclusion | unsupported material citation |
| factuality/drafting | invented facts, placeholders, template compliance | unlabelled invented Case fact |
| ShieldAI/security | injection, PII, egress, tool authorization, package integrity | critical policy/secret/egress violation |
| multilingual/accessibility | semantic parity, legal term preservation, UI a11y | supported-language regression |
| offline/performance | zero egress, device RAM/disk/latency, interruption | tier requirement miss |

## Evaluation Method
Maintain versioned, de-identified Case fixtures with gold Facts, jurisdiction/date constraints, expected authority anchors, required escalation outcomes, and permitted draft fields. Expert legal review establishes gold coverage and is required for each new domain pack. Results are segmented by language, legal domain, jurisdiction, device tier, corpus release, model release, and policy/workflow version. The model is never judge and jury: semantic verifiers inform evaluation but deterministic anchors and human review decide release eligibility.

```mermaid
sequenceDiagram
  participant P as Pack change
  participant X as Test/eval suite
  participant H as Legal/security reviewers
  participant R as Release registry
  P->>X: candidate model/corpus/policy/template
  X->>H: regressions and sampled artifacts
  H-->>R: approve, reject, or constrain scope
  R-->>P: signed release evidence
```

## Decisions and Risks
Generic LLM benchmarks are insufficient because they do not test legal authority, temporal applicability, or Case-state safety. Metric thresholds are versioned release policy, not hard-coded claims; no threshold allows a known critical security failure. The hard problem is curated gold data and expert capacity, so domain expansion must be gated by evaluation availability rather than feature demand.

