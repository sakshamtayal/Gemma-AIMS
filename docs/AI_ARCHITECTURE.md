# NyayaBot AI Architecture

## Executive Summary
Gemma is NyayaBot's reasoning engine, not its architecture. It receives a bounded Case projection, proposes typed updates or actions, and never directly controls persistence, authority selection, tools, or external actions. Terms such as Case, Fact, Strategy, Draft, and Trust Report are defined only in `DOMAIN_MODEL.md`.

## Design Decision: Bounded Observe-Act State Machine
Raw ReAct is rejected because free-form thought/action loops are hard to bound, audit, evaluate, and safely resume. A linear pipeline is rejected because new facts and research gaps require re-planning. NyayaBot uses a **bounded observe-act loop inside explicit Case states**: observe current projection; propose one allowed action; validate; execute deterministic capability; record normalized result; transition or stop. No hidden reasoning is persisted.

```mermaid
stateDiagram-v2
  [*] --> FrameCase
  FrameCase --> ClarifyFacts
  ClarifyFacts --> Research
  Research --> Plan
  Plan --> Draft
  Plan --> Verify
  Draft --> Verify
  Verify --> Present
  ClarifyFacts --> Escalate
  Research --> Escalate
  Verify --> ClarifyFacts
  Present --> [*]
```

## AI Workers and Gemma Integration
| Worker | Case projection | Typed proposal | Non-negotiable limit |
|---|---|---|---|
| intake extractor | User Goal, narrative, consent | candidate Facts/Issues | cannot confirm a Fact |
| question selector | required facts and known gaps | ranked question | cannot collect irrelevant PII |
| research planner | Issue, jurisdiction, date | authorized research request | cannot browse arbitrary web |
| synthesizer | authority bundle + confirmed Facts | Strategy claims/options | cannot cite model memory |
| drafter | reviewed template + Fact bindings | Draft artifact | cannot invent fields/facts |
| explainer | verified structured output | localized prose | cannot change legal effect |

One Gemma reasoning runtime is the hackathon baseline. An embedding model is a replaceable retrieval dependency, not an agent. Small local classifiers may be used for routing/safety only when they materially improve measured performance; a multi-model topology is not assumed.

## Planning, Tools, Memory, and Recovery
Plans are explicit Case artifacts: goal, preconditions, expected evidence, action class, risk, stop condition, and maximum steps. Tool calling is mediated by the broker in `API.md`; Gemma receives capability names and schemas, not secrets or arbitrary execution strings. Working memory is a size-bounded Case projection: confirmed facts, unresolved facts, active issue, current authority bundle, approved plan, and relevant artifact summaries. Persistent memory is the Case store; transcripts are not memory.

```mermaid
sequenceDiagram
  participant O as Orchestrator
  participant G as Gemma
  participant P as Policy
  participant T as Tool broker
  O->>G: Case projection + allowed actions
  G-->>O: one typed proposal
  O->>P: transition/action check
  alt permitted
    O->>T: registered capability invocation
    T-->>O: normalized result and receipt
  else blocked
    P-->>O: clarification, escalation, or refusal
  end
```

Schema failure gets one constrained repair attempt then a deterministic fallback. Tool/retrieval/model failures commit the current checkpoint and return a partial honest Case view. Exhausted budgets, source conflicts, or high-risk classification stop generation and route to clarification or escalation. Future specialist/fine-tuned models can replace a worker only behind the same contracts and evaluation gates.

