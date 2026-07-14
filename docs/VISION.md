# NyayaBot Vision

## Executive Summary
NyayaBot exists to reduce the access-to-justice gap for Indian citizens by making legal processes understandable, navigable, and private. It is an offline-first Legal Process Assistant: it converts a citizen's stated goal into a reviewable **Case**, evidence-backed options, drafts where supported, and a transparent trust report. It is not a lawyer, a court-filing robot, or a general chatbot.

## Mission
Enable a citizen to move from “I have a legal problem” to “I understand the next lawful step, why it applies, what remains unknown, and what I must review” without making internet access, data surrender, or opaque model reasoning a prerequisite.

## Product Philosophy
- **Case over conversation.** The Case is the durable object; messages are merely inputs to it.
- **Evidence over eloquence.** Legal propositions must be linked to verified authority, confirmed facts, or clearly labelled assumptions.
- **Agency over automation.** NyayaBot researches, organizes, explains, and drafts; the citizen chooses and performs consequential actions.
- **Local by default.** Inference, retrieval, evidence processing, and storage do not require network egress.
- **Honest uncertainty.** Incomplete facts, outdated corpus releases, source conflicts, and jurisdiction gaps are outcomes, not hidden defects.
- **Open governance.** Source policies, evaluations, workflows, and security controls are inspectable and versioned.

```mermaid
flowchart LR
  G[Citizen goal] --> C[Case]
  C --> F[Confirmed facts and evidence]
  F --> A[Applicable authority]
  A --> S[Options and strategy]
  S --> D[Reviewable draft or next action]
  D --> T[Trust report]
  T --> U[Citizen-controlled decision]
```

## Problems Addressed
| Barrier | Architectural response | Boundary |
|---|---|---|
| Fragmented, technical legal information | versioned primary-source corpus and citation service | does not claim corpus completeness |
| Unclear procedural next step | Case workflow and material-fact questions | does not decide disputed facts |
| Expensive/inaccessible drafting | template-constrained, fact-confirmed drafts | does not sign, send, file, or represent |
| Privacy risk in asking for help | encrypted local Case data; opt-in connectors | device security still matters |
| Language and literacy barriers | localized explanation with canonical legal sources | translation is not authoritative law |

## Non-Goals
- Substitute for an advocate, legal-aid provider, court, police, or official portal.
- Case-outcome prediction, legal guarantees, or final legal determinations.
- Autonomous external actions, payments, signatures, communications, or filings.
- Training on Case data or central collection of legal narratives by default.
- Advice intended to evade lawful investigation, destroy evidence, harass a party, or facilitate wrongdoing.

## Strategic Decisions
A cloud-first assistant, a free-form legal chatbot, and a generic document generator are rejected. Each makes the model or interface central and obscures the state, sources, consent, and user decision that a legal process requires. `DOMAIN_MODEL.md` is the binding definition of the Case and its artifacts; all other documents consume it rather than redefining these concepts.

## Risks and Evolution
Coverage must grow by reviewed jurisdiction and domain packs, not by unqualified national claims. Institutional review and official-service connectors may be added, but only if they preserve Case ownership, source provenance, consent, and explicit human confirmation.

