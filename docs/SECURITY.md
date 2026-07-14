# NyayaBot Security Architecture

## Executive Summary
NyayaBot protects both sensitive Case data and the integrity of legal process guidance. Security applies to every `DOMAIN_MODEL.md` entity, to local APIs, model and corpus supply chains, hostile Evidence, capability execution, and updates. Privacy, source integrity, and safe workflow control are security properties.

## Trust Boundaries and Threat Model
```mermaid
flowchart LR
  U[Citizen/UI] --> G[Loopback gateway]
  G --> O[Case orchestrator]
  O --> M[Restricted Gemma process]
  O --> P[Sandboxed Evidence parser]
  O --> D[Encrypted Case store]
  O --> T[Tool broker]
  R[Signed release channel] --> I[Pack installer]
  T -. explicit consent .-> X[External connector]
```

| Threat | Asset/entry point | Primary controls |
|---|---|---|
| prompt injection | User Goal, Evidence, retrieved text | data/instruction isolation, provenance, policy, schema constraints |
| corpus/model tampering | release packs | signature, hash, trust root, rollback/expiry policy |
| document malware/DoS | Evidence upload | quarantine, type/size/time limits, parser sandbox, no macros |
| data disclosure | Case store, logs, exports | encryption, least privilege, redacted logs, consent, egress deny |
| unauthorized action | capability/connector | token, allowlist, confirmation, receipt, idempotency |
| local API abuse | browser/other local process | loopback binding, origin checks, scoped sessions, anti-replay |
| stale law/citation laundering | Applicable Law/Citation | effective-date and anchor/support verification |

## Required Controls
Use per-Case envelope encryption and platform keystores; isolate model and parser processes from arbitrary network, database, and filesystem access; bind API only to loopback with session/origin validation; verify every release manifest and artifact; pin dependencies and produce SBOMs; and record redacted Audit Events. Evidence bytes retain content hash and derivation chain. Network egress is blocked by default, not merely hidden in the UI.

```mermaid
sequenceDiagram
  participant I as Installer/runtime
  participant V as Verifier
  participant Q as Quarantine
  participant A as Audit
  I->>V: Model, corpus, policy, or Evidence artifact
  alt verification fails
    V->>Q: isolate/deny use
    Q->>A: redacted security event
  else passes
    V-->>I: scoped approved handle
  end
```

## Privacy, Incident, and Residual Risk
No raw Case prompts, logs, or telemetry leave the device by default. Any connector exposes purpose, fields, destination, expiry, and revocation in a ConsentGrant. Incident procedures cover invalid legal source, package compromise, privacy exposure, and unsafe artifact: contain, preserve redacted audit evidence, revoke pack/connector, notify affected operators/users where applicable, and issue a corrective release. Offline-first reduces egress risk but does not secure an infected or shared device; that residual risk must be disclosed.

