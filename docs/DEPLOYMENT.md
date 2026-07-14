# NyayaBot Deployment Architecture

## Executive Summary
NyayaBot ships as a signed offline-capable bundle: application, local runtime, approved Gemma variant, corpus/index pack, policy/templates/workflows, and verification manifests. The deployed product must function with no network and must not silently replace local reasoning or research with cloud services. Package compatibility is defined against the versioned Case contracts in `DOMAIN_MODEL.md`.

## Package and Platform Model
```mermaid
flowchart TB
  M[Signed compatibility manifest] --> A[Application + local API]
  M --> G[Gemma runtime/model/tokenizer]
  M --> C[Corpus, FTS/vector/graph]
  M --> P[Policies/templates/workflows]
  A --> S[Encrypted Case storage]
  A --> G
  A --> C
```

| Tier | Target | Boundaries |
|---|---|---|
| Lite | supported low-resource laptop/mobile | compact model, selected pack, lexical retrieval, limited parsing |
| Standard | modern consumer desktop/laptop | hybrid retrieval, reranking, local document processing |
| Institutional | managed/on-premises environment | managed identities, reviewer flow, central pack administration |

## Installation, Updates, and Operations
The installer verifies signatures, hashes, compatibility, licenses, and disk requirements before atomic activation. A release is staged and health-checked before replacing the active release; failed verification retains the working version. Corpus delta updates become a new signed corpus release, while existing Case artifacts retain their VersionBundle and are never silently reinterpreted. Connected update checks transmit no Case content.

```mermaid
sequenceDiagram
  participant U as User/admin
  participant I as Installer
  participant V as Manifest verifier
  participant S as Local releases
  U->>I: install/update request
  I->>V: verify signatures/hashes/compatibility
  V->>S: stage release if valid
  S-->>I: health check then atomic activate
  I-->>U: active version or retained prior version
```

## Decisions, Risks, and Evolution
A browser-only and container-only consumer strategy is rejected: storage, inference, sandboxing, key handling, and installation reliability are inadequate or burdensome. Publish actual tested hardware requirements, latency, storage, supported languages, and document limits per tier; do not infer performance from a model label. Future accelerator runtimes, language packs, and institutional servers are package extensions behind the same signed manifest and Case contracts.
