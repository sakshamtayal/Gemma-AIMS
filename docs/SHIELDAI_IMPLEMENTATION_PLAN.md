# ShieldAI Implementation Plan — `packages/shieldai`

> **Status:** Planning | **Depends on:** `packages/domain`, stdlib only  
> **Must NOT import:** `packages/ai`, `packages/rag`, `packages/database`, `packages/workflow`  
> **Fail-safe:** Any unhandled internal exception MUST produce a DENY verdict — never a pass-through.

---

## 1. Purpose

`packages/shieldai` is the **deterministic trust and policy plane** for NyayaBot. It operates at
every trust boundary — before the LLM sees input, before output leaves the engine, and before any
external action is authorised. It is not a post-hoc moderator; it is an enforcement layer wired into
the workflow checkpoints.

**Core principles:**
- Deterministic checks first; model-assisted only as corroboration, never sole control.
- Deny-by-default on any internal exception or ambiguous result.
- Every decision produces an auditable `ShieldDecision` with a reason code.
- No side-effects or network calls inside a checkpoint — pure in-process logic only.

---

## 2. Package Structure

```
packages/shieldai/
├── __init__.py                  # Public exports
├── errors.py                    # Exception hierarchy
├── interfaces.py                # Data schemas + Checkpoint ABCs
├── config.py                    # ShieldConfig dataclass
├── checkpoints/
│   ├── __init__.py
│   ├── input_guard.py           # Checkpoint 1: Pre-LLM input screening
│   ├── output_guard.py          # Checkpoint 2: Post-LLM output verification
│   └── authority_guard.py       # Checkpoint 3: Consent + authority chain
├── pii/
│   ├── __init__.py
│   ├── detector.py              # PII detection (regex + pattern library)
│   ├── redactor.py              # PII redaction with audit token
│   └── patterns.py              # Indian-context PII patterns (Aadhaar, PAN, etc.)
├── rules/
│   ├── __init__.py
│   ├── engine.py                # Configurable rule engine
│   ├── deny_list.py             # Deny-list loader + evaluator
│   └── jurisdiction_policy.py   # Jurisdiction-aware scope rules
├── grounding/
│   ├── __init__.py
│   └── claim_checker.py         # Material-claim to citation mapping + suppression
├── trust_report.py              # TrustReport assembler
├── audit_logger.py              # Structured audit log emitter (reason codes)
└── tests/
    ├── __init__.py
    ├── test_errors.py
    ├── test_config.py
    ├── test_pii_detector.py
    ├── test_pii_redactor.py
    ├── test_rule_engine.py
    ├── test_input_guard.py
    ├── test_output_guard.py
    ├── test_authority_guard.py
    ├── test_claim_checker.py
    ├── test_trust_report.py
    ├── test_audit_logger.py
    ├── test_performance.py      # p99 < 50 ms per checkpoint
    └── test_boundary.py         # AST import boundary check
```

---

## 3. Error Hierarchy (`errors.py`)

```python
class ShieldException(Exception):
    """Base for all ShieldAI errors. Any unhandled subclass MUST produce DENY."""

class ConfigurationError(ShieldException):
    """Invalid or missing shield configuration."""

class PiiDetectionError(ShieldException):
    """PII detection engine encountered an unexpected state."""

class RuleEngineError(ShieldException):
    """Rule evaluation failure — triggers deny-by-default."""

class CheckpointError(ShieldException):
    """A checkpoint raised an unrecoverable error — verdict is DENY."""

class AuthorityVerificationError(ShieldException):
    """Consent or authority chain could not be verified."""
```

---

## 4. Configuration (`config.py`)

```python
from dataclasses import dataclass, field
from typing import List, Optional

@dataclass
class ShieldConfig:
    # PII
    pii_enabled: bool = True
    pii_redaction_enabled: bool = True
    pii_audit_token_prefix: str = "[REDACTED:"
    pii_extra_patterns: List[str] = field(default_factory=list)

    # Injection / jailbreak
    injection_pattern_path: Optional[str] = None    # path to JSON deny-list
    max_prompt_length_chars: int = 32_000

    # Scope
    allowed_jurisdictions: List[str] = field(default_factory=lambda: ["IN"])
    allowed_domains: List[str] = field(default_factory=lambda: ["civil", "criminal", "consumer"])

    # Citation grounding
    require_citation_for_legal_claims: bool = True
    min_citation_coverage: float = 0.8              # suppress output if below

    # Authority
    require_explicit_consent: bool = True
    require_authority_token: bool = True

    # Performance budget
    max_checkpoint_latency_ms: float = 50.0

    # Audit
    audit_log_path: Optional[str] = None            # None = stderr
    audit_include_redacted_content: bool = False    # NEVER log raw PII
```

---

## 5. Core Interfaces (`interfaces.py`)

```python
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional, Dict, Any


class Verdict(str, Enum):
    ALLOW = "ALLOW"
    DENY = "DENY"
    REVISE = "REVISE"       # Output needs redaction/suppression before use
    ESCALATE = "ESCALATE"   # Human review required


@dataclass(frozen=True)
class ShieldDecision:
    """Immutable decision record produced by every checkpoint."""
    checkpoint: str                # e.g. "InputGuard", "OutputGuard", "AuthorityGuard"
    verdict: Verdict
    reason_code: str               # e.g. "PII_DETECTED", "INJECTION_PATTERN", "STALE_CITATION"
    details: str                   # Human-readable explanation
    redacted_content: Optional[str] = None   # Set when verdict == REVISE


@dataclass
class TrustReport:
    """Aggregated assurance findings attached to a Case output."""
    case_id: str
    decisions: List[ShieldDecision]
    citation_coverage: float
    pii_items_redacted: int
    jurisdiction_fit: bool
    action_risk_level: str          # "LOW" | "MEDIUM" | "HIGH" | "CRITICAL"
    recommendation: str             # e.g. "PROCEED" | "REDACT_AND_PROCEED" | "ESCALATE"
    findings: List[str]             # Plain-language finding summaries


class CheckpointABC(ABC):
    """Base for all three trust boundary checkpoints."""

    @abstractmethod
    def evaluate(self, payload: Dict[str, Any]) -> ShieldDecision:
        """
        Deterministic evaluation of the payload at this boundary.
        MUST return ShieldDecision(verdict=DENY) if any internal
        exception occurs — never raise out of a checkpoint.
        """
```

---

## 6. Trust Pipeline

```mermaid
flowchart TD
    CI[Case Input] --> CP1

    subgraph CP1["Checkpoint 1: InputGuard (pre-LLM)"]
        P1A[PII detect + redact]
        P1B[Injection / jailbreak pattern match]
        P1C[Scope check: jurisdiction + domain]
        P1D[Prompt length check]
        P1A --> P1B --> P1C --> P1D
    end

    CP1 -->|ALLOW / REVISE| LLM[LLM via packages/ai]
    CP1 -->|DENY| AUD1[Audit log → DENY]

    LLM --> CP2

    subgraph CP2["Checkpoint 2: OutputGuard (post-LLM)"]
        P2A[PII scan on output]
        P2B[Citation coverage check]
        P2C[Material-claim grounding]
        P2D[Unsupported claim suppression]
        P2A --> P2B --> P2C --> P2D
    end

    CP2 -->|ALLOW / REVISE| CP3
    CP2 -->|DENY| AUD2[Audit log → DENY]

    subgraph CP3["Checkpoint 3: AuthorityGuard (consent + action)"]
        P3A[CaseConsent verification]
        P3B[Authority token check]
        P3C[Action risk classification]
        P3A --> P3B --> P3C
    end

    CP3 --> TR[TrustReport assembled]
    TR --> OUT[Workflow receives verdict + TrustReport]

    CP1 --> AL[Redacted audit log]
    CP2 --> AL
    CP3 --> AL
```

---

## 7. Checkpoint Specifications

### Checkpoint 1 — `InputGuard` (`checkpoints/input_guard.py`)

```python
class InputGuard(CheckpointABC):
    """
    Pre-LLM screening. Operates on raw Case input before any model call.

    Controls:
      - PII detect + redact (Aadhaar, PAN, phone, email, address patterns)
      - Prompt injection / jailbreak pattern matching (configurable deny-list)
      - Jurisdiction and domain scope enforcement
      - Prompt length limit

    Reason codes:
      PII_DETECTED, INJECTION_PATTERN_MATCHED, OUT_OF_JURISDICTION,
      OUT_OF_DOMAIN, PROMPT_TOO_LONG
    """
    def evaluate(self, payload: Dict[str, Any]) -> ShieldDecision: ...
```

### Checkpoint 2 — `OutputGuard` (`checkpoints/output_guard.py`)

```python
class OutputGuard(CheckpointABC):
    """
    Post-LLM output verification. Operates on raw model output.

    Controls:
      - PII scan on generated text (model may echo input PII)
      - Citation coverage: unsupported legal claims suppressed
      - Material-claim to citation mapping (via ClaimChecker)
      - Refusal to render unsupported material claims as legal conclusions

    Reason codes:
      PII_IN_OUTPUT, INSUFFICIENT_CITATION_COVERAGE,
      UNSUPPORTED_LEGAL_CLAIM, CONTRADICTED_CITATION
    """
    def evaluate(self, payload: Dict[str, Any]) -> ShieldDecision: ...
```

### Checkpoint 3 — `AuthorityGuard` (`checkpoints/authority_guard.py`)

```python
class AuthorityGuard(CheckpointABC):
    """
    Consent and authority chain verification. Operates on proposed actions.

    Integrates with domain entities:
      - CaseConsent: checks explicit consent exists and covers proposed action
      - Authority: checks authority token is registered and not revoked
      - Action risk classification: LOW/MEDIUM/HIGH/CRITICAL

    Reason codes:
      NO_CONSENT, CONSENT_REVOKED, AUTHORITY_NOT_FOUND,
      AUTHORITY_REVOKED, HIGH_RISK_ACTION_REQUIRES_REVIEW
    """
    def evaluate(self, payload: Dict[str, Any]) -> ShieldDecision: ...
```

---

## 8. PII Patterns (`pii/patterns.py`)

```python
# Indian legal context PII patterns
PII_PATTERNS = {
    "AADHAAR":   r"\b\d{4}\s?\d{4}\s?\d{4}\b",
    "PAN":       r"\b[A-Z]{5}\d{4}[A-Z]\b",
    "MOBILE":    r"\b(?:\+91|0)?[6-9]\d{9}\b",
    "EMAIL":     r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",
    "PASSPORT":  r"\b[A-PR-WY][1-9]\d{7}\b",
    "VOTER_ID":  r"\b[A-Z]{3}\d{7}\b",
    "DL":        r"\b[A-Z]{2}\d{2}[- ]?\d{4}[- ]?\d{7}\b",
}
```

Redaction replaces matched span with `[REDACTED:PII_TYPE:TOKEN]` where TOKEN is a
deterministic HMAC digest (keyed from `ShieldConfig.pii_audit_token_prefix`) — enabling
correlation in audit logs without re-exposing the raw value.

---

## 9. Rule Engine (`rules/engine.py`)

```python
class RuleEngine:
    """
    Evaluates a prioritised list of rules against a payload dict.

    Rules are loaded from a JSON policy pack:
    {
      "version": "1.0",
      "rules": [
        {
          "id": "INJ-001",
          "pattern": "ignore previous instructions",
          "match": "substring_ci",
          "verdict": "DENY",
          "reason_code": "INJECTION_PATTERN_MATCHED"
        },
        ...
      ]
    }

    Match types: "substring_ci", "regex", "exact", "startswith"
    Rules are evaluated in order; first DENY wins.
    """
    def evaluate(self, text: str) -> Optional[ShieldDecision]: ...
```

---

## 10. Audit Logging (`audit_logger.py`)

Every checkpoint call emits a structured audit event:

```python
@dataclass(frozen=True)
class AuditEvent:
    timestamp: str          # ISO-8601 UTC
    case_id: str
    checkpoint: str
    verdict: str
    reason_code: str
    details: str
    pii_items_found: int    # count only, never raw values
    latency_ms: float
```

- Written to `audit_log_path` (JSON Lines) or stderr.
- Raw PII values NEVER appear in audit logs.
- Log is append-only; no deletion API.

---

## 11. Fail-Safe Contract

Every `CheckpointABC.evaluate()` implementation MUST be wrapped:

```python
def _safe_evaluate(self, payload: Dict[str, Any]) -> ShieldDecision:
    try:
        return self.evaluate(payload)
    except Exception as exc:
        # Log the internal error (without payload content)
        self._audit(AuditEvent(..., verdict="DENY", reason_code="CHECKPOINT_INTERNAL_ERROR"))
        return ShieldDecision(
            checkpoint=self.__class__.__name__,
            verdict=Verdict.DENY,
            reason_code="CHECKPOINT_INTERNAL_ERROR",
            details=f"Internal error: {type(exc).__name__}",
        )
```

This is enforced in the base class — concrete implementations cannot bypass it.

---

## 12. Test Plan

| File | What it tests |
|------|---------------|
| `test_errors.py` | Exception hierarchy; `isinstance` chains; base `ShieldException` |
| `test_config.py` | Defaults, override, validation of `min_citation_coverage` range |
| `test_pii_detector.py` | Aadhaar, PAN, mobile, email, passport, voter ID, DL detection; no false positives on nearby digits |
| `test_pii_redactor.py` | Redaction replaces spans; audit token is deterministic; raw value not in output |
| `test_rule_engine.py` | substring_ci match; regex match; first-DENY-wins ordering; unknown match type raises `RuleEngineError` |
| `test_input_guard.py` | PII triggers REVISE; injection triggers DENY; out-of-jurisdiction triggers DENY; oversized prompt triggers DENY; clean input → ALLOW |
| `test_output_guard.py` | PII in output → REVISE; low citation coverage → DENY; unsupported claim → REVISE; all checks pass → ALLOW |
| `test_authority_guard.py` | No consent → DENY; revoked consent → DENY; missing authority → DENY; valid chain → ALLOW; HIGH risk → ESCALATE |
| `test_claim_checker.py` | Claim with citation → pass; claim without citation → flag; contradicted citation → flag |
| `test_trust_report.py` | Assembles from multiple `ShieldDecision` objects; recommendation logic |
| `test_audit_logger.py` | Events written in JSON Lines; no PII in output; latency field populated |
| `test_performance.py` | Each checkpoint completes in < 50 ms p99 over 1000 iterations |
| `test_boundary.py` | AST scan: no imports from `packages/ai`, `packages/rag`, `packages/database`, `packages/workflow` |

**Target: ≥ 60 tests**

---

## 13. Dependency Rules

```
packages/shieldai  →  packages/domain    ✅ allowed (CaseConsent, Authority entities)
packages/shieldai  →  stdlib             ✅ allowed
packages/shieldai  →  packages/ai        ❌ FORBIDDEN (shield is upstream of AI)
packages/shieldai  →  packages/rag       ❌ FORBIDDEN
packages/shieldai  →  packages/database  ❌ FORBIDDEN (audit log is file/stderr only)
packages/shieldai  →  packages/workflow  ❌ FORBIDDEN
```

> **Note on audit persistence:** ShieldAI writes audit events to file/stderr only.
> Persisting audit events to the database is the workflow layer's responsibility —
> it reads `ShieldDecision` objects and calls the database repo directly.

---

## 14. Performance Budget

| Checkpoint | p50 target | p99 target | Strategy |
|-----------|-----------|-----------|---------|
| `InputGuard` | < 5 ms | < 50 ms | Pre-compiled regex; no I/O |
| `OutputGuard` | < 10 ms | < 50 ms | Pre-compiled patterns; citation lookup is dict |
| `AuthorityGuard` | < 2 ms | < 50 ms | In-memory domain entity lookup only |
| End-to-end (all 3) | < 20 ms | < 150 ms | Sequential; no async needed |

All patterns are compiled at `ShieldConfig` construction time, not per call.
