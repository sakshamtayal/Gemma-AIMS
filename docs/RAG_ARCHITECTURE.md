# NyayaBot Legal Knowledge Architecture

## Executive Summary
RAG is the legal knowledge engine for `Applicable Law` and `Citation` in `DOMAIN_MODEL.md`. It is a signed, versioned evidence supply chain, not a collection of PDFs or a live web-search feature. Retrieval returns legal authority with source anchors, applicability metadata, and gaps; it does not decide a Case strategy.

## Corpus and Ingestion
Authority priority is official gazette/authenticated statutes, official court decisions, official procedure/forms, then clearly labelled reviewed secondary material. Each source records issuer, canonical reference, source class, jurisdiction, language, publication/effective dates, amendment/treatment relations, checksum, parser/editorial version, license, and release manifest.

```mermaid
flowchart LR
  R[Approved source registry] --> A[Acquire/verify]
  A --> P[Sandbox parse/OCR]
  P --> S[Legal structure extraction]
  S --> Q[Editorial quality gate]
  Q --> I[Immutable source version]
  I --> F[FTS lexical index]
  I --> V[Vector index]
  I --> G[Authority graph]
  F --> H[Hybrid retrieval]
  V --> H
  G --> H
```

## Hierarchical Retrieval
Chunk statutes by Act/chapter/section/subsection/proviso/explanation/schedule, and judgments by court/bench/decision/paragraph. Fixed-size chunks may assist embedding but never replace legal anchors or hierarchy. Search applies jurisdiction and effective-date filters before reciprocal-rank fusion of lexical, multilingual semantic, and graph candidates; it then reranks, diversifies, expands essential parent/definition context, and resolves anchors.

## Knowledge Graph, Amendments, and Citations
The graph stores cross-reference, definition, amendment, repeal, cited-by, overruled, distinguished, and procedural relation edges with source/version evidence. Traversal is bounded and diagnostic: graph relevance does not prove applicability. `Citation` verification checks immutable anchor existence, authority class, effective time, jurisdiction, proposition support, contradiction, and source-release integrity. The synthesizer receives only verified authority bundles.

```mermaid
sequenceDiagram
  participant O as Orchestrator
  participant R as Retrieval
  participant F as FTS/vector/graph
  participant C as Citation service
  O->>R: Issue, confirmed facts, date, jurisdiction
  R->>F: filtered candidate search
  F-->>R: ranked structured candidates
  R->>C: resolve anchors/treatment/effective dates
  C-->>O: evidence bundle, conflicts, exclusions, release ID
```

## Evaluation and Trade-offs
Measure controlling-authority recall, section/paragraph-anchor accuracy, citation support precision, stale-law exclusion, conflict detection, multilingual parity, latency, and corpus-release regressions. Pure vector search is rejected because legal citations require exact and temporal retrieval; pure keyword search fails citizen language. Live web retrieval is optional, separately labelled, and cannot become authoritative corpus content without ingestion review. Major risks are OCR, source licensing, amendment lag, and state procedures; signed packs and narrow coverage claims are the mitigation.

