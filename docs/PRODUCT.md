# NyayaBot Product Architecture

## Executive Summary
NyayaBot is a local Case workspace for Indian legal processes. A citizen describes a goal; NyayaBot builds and maintains the Case defined in `DOMAIN_MODEL.md`, gathers only material facts, retrieves approved authority, presents options, drafts supported artifacts, and exposes a Trust Report. Chat is an interaction style, not the product model.

## Product Goals
- Give citizens a comprehensible and actionable procedural path.
- Make every material legal statement inspectable.
- Retain user control over facts, evidence, drafts, exports, and connected features.
- Work on supported hardware with no network connection after installation.

## What It Is and Is Not
| It is | It is not |
|---|---|
| Case-based legal-process assistance | legal representation or legal advice with guaranteed outcomes |
| local research, organization, explanation, and drafting | a general chatbot or unbounded web-search agent |
| evidence/source-aware workflow | an autonomous filing, email, payment, or signature service |
| multilingual access layer | an assertion that translated law supersedes source-language authority |

## Supported v1 Capabilities
- Case intake, urgency screening, fact confirmation, and evidence inventory.
- Clearly scoped legal domain and jurisdiction packs with source-backed procedural guidance.
- Timeline creation and deterministic deadline calculation when required data is present.
- Hybrid research over approved corpus releases, with cited applicable authority and coverage gaps.
- Constrained drafts from reviewed templates and user-confirmed facts.
- Trust Report, local export, deletion, and legal-aid/professional escalation.

## Unsupported Capabilities
Unsupported jurisdictions/domains, contested fact finding, litigation strategy selection, outcome prediction, legal representation, autonomous communication/filing, and unofficial sources as sole authority. For these, NyayaBot records the limitation in the Case and directs the user to qualified assistance or primary-source navigation.

## Personas and Core Cases
| Persona | Primary need | Product outcome |
|---|---|---|
| Citizen in a common dispute | understand rights and next procedural steps | source-linked strategy and timeline |
| Citizen preparing an application/notice | turn confirmed facts into a document | reviewable draft with open fields |
| Legal-aid worker | organize intake and research consistently | Case summary with provenance |
| Trusted supporter | assist without appropriating a case | explicitly granted, scoped access |

```mermaid
sequenceDiagram
  participant C as Citizen
  participant N as NyayaBot
  participant K as Case
  C->>N: Describe goal
  N->>K: Create facts, questions, workflow state
  N-->>C: Request only material clarification
  C->>N: Confirm facts/evidence
  N-->>C: Sources, options, trust report, draft when supported
```

## Product Boundaries and Trade-offs
Fact confirmation imposes friction, but eliminates hidden factual invention. A narrow v1 limits apparent breadth, but makes source freshness, evaluation, and templates defensible. The UI must never imply a professional-client relationship or conceal what data will leave the device. Future packs are product modules governed by source, template, workflow, and evaluation release criteria.

