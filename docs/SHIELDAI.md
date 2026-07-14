# ShieldAI Legal Trust Layer

## Executive Summary
ShieldAI is the assurance and policy plane for NyayaBot. It governs how `Case` inputs, `Evidence`, `Applicable Law`, `Strategy`, `Draft`, and `Trust Report` defined in `DOMAIN_MODEL.md` are accepted, transformed, and presented. It is not a final moderation pass or a model that declares content “safe.”

## Principles
Apply gates at every trust boundary; use deterministic checks where possible; treat all retrieved and uploaded content as untrusted data; require claim-level support; and report limitations as Trust Report findings. Deny-by-default applies to capabilities and external actions.

```mermaid
flowchart LR
  I[Case input] --> IN[Input: PII, injection, scope]
  IN --> PL[Plan/transition policy]
  PL --> RE[Retrieval: provenance and applicability]
  RE --> TO[Tool: capability and consent]
  TO --> OU[Output: facts, citations, grounding, disclosure]
  OU --> EX[Export/telemetry privacy]
  IN --> AU[Redacted audit findings]
  OU --> AU
```

## Control Matrix
| Concern | Primary control | Result |
|---|---|---|
| prompt injection/jailbreak | instruction-data separation, provenance labels, patterns/classifier, schema constraints | sanitize, quarantine, or block |
| PII/privacy | local detection, sensitivity tags, minimization, destination consent | mask, retain locally, or require consent |
| legal scope | domain/jurisdiction/workflow policy | restrict or escalate |
| tool authority | registered capability, action class, token, confirmation | allow, deny, or require review |
| citation integrity | anchor/time/jurisdiction/authority checks | invalid citation removed/blocked |
| grounding | material-claim mapping to Fact/authority/assumption | unsupported claim suppressed |
| risk | urgency, irreversibility, harm, coverage | constrained path/escalation |

## Hallucination Prevention and Trust Reports
No classifier “detects hallucinations” reliably. ShieldAI prevents it by requiring typed claims, absence-of-fact checks, constrained templates, proposition-level citations, contradiction checks, and refusal to render unsupported material claims as legal conclusions. A Trust Report is derived from evidence: citation coverage/integrity, source currency, fact completeness, jurisdiction fit, action risk, privacy exposure, and recommendation. It is not a single confidence score.

```mermaid
sequenceDiagram
  participant O as Orchestrator
  participant S as ShieldAI
  participant C as Citation service
  O->>S: Strategy/Draft and Case provenance
  S->>C: resolve material-claim citations
  C-->>S: anchor/applicability findings
  S-->>O: allow/revise/escalate + Trust Report findings
```

## Decisions, Risks, and Evolution
Post-generation-only moderation is rejected because privacy, injection, and tool harm occur earlier. Model-assisted checks are allowed only as corroboration for semantic tasks, not as the sole security control. Strict assurance may raise abstention and latency; that is preferable to fluent unsupported legal output. Policy packs can evolve by domain/jurisdiction but require signed releases, adversarial tests, and cannot expand tool privileges without review.

