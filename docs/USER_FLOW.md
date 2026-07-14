# NyayaBot Case Workflow

## Executive Summary
This document defines how a citizen moves a Case through its lifecycle. Entity meanings and ownership are normative in `DOMAIN_MODEL.md`. The workflow is a state machine, not an open-ended conversational loop.

## Flow Principles
- Ask only questions required by an active workflow path.
- Make fact, evidence, authority, and assumption provenance visible before strategy or drafting.
- Never defer emergency guidance behind research.
- Persist after each transition and permit correction, pause, deletion, and export.

## Primary Case Journey
```mermaid
flowchart TD
  A[Create or resume Case] --> B[Record User Goal]
  B --> C{Emergency/high-risk indicator?}
  C -- yes --> D[Immediate referral and constrained Case capture]
  C -- no --> E[Propose facts and legal issues]
  E --> F[Citizen confirms/corrects material facts]
  F --> G{Facts/evidence sufficient?}
  G -- no --> H[Explain and ask next material question]
  H --> F
  G -- yes --> I[Retrieve Applicable Law]
  I --> J{Authority current, applicable, sufficient?}
  J -- no --> K[Record gap/conflict and escalate or update]
  J -- yes --> L[Build Strategy and Timeline]
  L --> M{Supported Draft requested?}
  M -- yes --> N[Generate constrained Draft]
  M -- no --> O[Verify Strategy]
  N --> O
  O --> P[Trust Report]
  P --> Q[Citizen review, export, or revise Case]
```

## Branches and Guards
| Branch | Guard | Required behavior |
|---|---|---|
| emergency | imminent harm, detention, violence, urgent deadline | present local emergency/legal-aid route; do not claim resolution |
| unsupported scope | no approved pack for issue/jurisdiction | state boundary; no synthetic legal conclusion |
| stale/conflicting authority | effective-date or treatment check fails | expose conflict/corpus date; restrict output; escalate |
| malicious upload | parser/safety gate fails | quarantine Evidence; allow manual facts |
| insufficient resources | model/index unavailable | preserve Case; provide local deterministic search or resumable state |
| external action | any network write/publish/send | separate consent, preview, confirmation, receipt; disabled in v1 |

```mermaid
sequenceDiagram
  participant U as Citizen
  participant UI as Case workspace
  participant O as Orchestrator
  participant R as Research
  participant S as ShieldAI
  U->>UI: Goal / confirmation / evidence
  UI->>O: Authorized Case command
  O->>S: Gate input and transition
  O->>R: Research only after material frame exists
  R-->>O: Authorities and gaps
  O->>S: Verify strategy or draft
  S-->>UI: Trust findings and permitted next actions
```

## Decisions and Risks
The system does not use a fixed wizard because Cases branch and users correct facts. It also rejects unbounded “agent autonomy”: the model may propose next actions, but orchestrator guards determine the next allowed Case transition. Workflow definitions are versioned domain packs, enabling future procedures without prompt-only behavior.

