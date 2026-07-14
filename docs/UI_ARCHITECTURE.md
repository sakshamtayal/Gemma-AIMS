# NyayaBot UI Architecture

## Executive Summary
The NyayaBot UI is a local Case workspace for the entities in `DOMAIN_MODEL.md`, not a scrolling chatbot. It begins with a citizen's legal goal but continuously exposes Fact confirmation, Evidence, authority, Strategy, Timeline, Draft, and Trust Report as inspectable Case surfaces.

## Principles
Show why information is requested; distinguish assertion from confirmation; use accessible plain language without hiding legal anchors; preserve state across device interruptions; and make local-only/connected data use explicit. The UI must not create the impression of legal representation or certainty.

```mermaid
flowchart TB
  H[Case header: language, privacy, corpus status] --> Q[Goal / questions]
  H --> F[Facts and assumptions]
  H --> E[Evidence panel]
  H --> R[Authority/source drawer]
  H --> S[Strategy and Timeline]
  H --> D[Draft review]
  H --> T[Trust Report]
```

## Surface Contract
| Surface | Case entities | Required behavior |
|---|---|---|
| Goal/question pane | User Goal, Fact | show materiality; allow decline/correction |
| Fact panel | Fact, Legal Issue | show provenance/status and competing classification |
| Evidence panel | Evidence, Timeline | show integrity/quarantine/retention and extracted claims |
| Source drawer | Applicable Law, Citation | show anchor, authority, effective date, corpus release |
| Strategy/timeline | Strategy, Timeline | separate options, assumptions, dependencies, urgency |
| Draft panel | Draft | highlight unbound fields and require review |
| Trust panel | Trust Report | show limitations, freshness, coverage, privacy, escalation |

## Responsive, Accessible, Offline Behavior
Desktop permits split panels; mobile uses stable tabs/sheets without hiding the active task, urgent action, or privacy state. Support keyboard operation, screen readers, contrast, non-color status indicators, scalable text, localized UI, low-literacy explanations, and print/export summaries. Offline state reports `local-only`, active corpus release date, queued work, and explicitly enabled connector use; connectivity alone never implies legal freshness.

```mermaid
sequenceDiagram
  participant U as Citizen
  participant W as Workspace
  participant F as Fact/Evidence views
  participant T as Trust/Source views
  U->>W: Describe goal
  W->>F: Display candidates and request confirmation
  U->>F: Confirm/correct/attach evidence
  W->>T: Render sources, strategy, and verification status
  T-->>U: Reviewable next action or escalation
```

## Decisions and Evolution
An agent-first chat interface is rejected because it hides Case state and source context. Feature-page navigation is rejected because citizens need a task workspace. Voice, assisted mode, and legal-aid reviewer views are future presentations of the same Case projection; they cannot bypass consent, provenance, or Trust Report rendering.

