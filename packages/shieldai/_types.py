"""Shared types for ShieldAI guards and verifiers.

All types are frozen dataclasses — immutable, hashable, deterministic.
No model inference, no I/O, no side effects.
"""

from dataclasses import dataclass, field
from typing import Tuple, Optional, Any, Dict
from packages.domain import Citation, Draft, RiskLevel


@dataclass(frozen=True)
class PIIDetection:
    """A single PII match detected in text."""
    category: str          # 'aadhaar', 'pan', 'mobile', 'email', 'voter_id', 'passport', 'name'
    value: str             # matched text
    start_char: int        # character offset
    end_char: int          # character offset


@dataclass(frozen=True)
class GroundingResult:
    """Result of checking a single claim against supporting citations."""
    claim_text: str
    supported: bool
    matched_citations: Tuple[str, ...] = ()       # citation IDs that support this claim
    missing_evidence: Tuple[str, ...] = ()         # what evidence was missing
    confidence: float = 0.0                        # 0.0-1.0


@dataclass(frozen=True)
class CitationResult:
    """Aggregate result from existence + integrity checks for one citation."""
    citation_id: str
    exists: bool
    integrity_ok: bool
    jurisdiction_match: bool
    effective_period_valid: bool
    errors: Tuple[str, ...] = ()


@dataclass(frozen=True)
class InputVerdict:
    """Result of input guard check."""
    allowed: bool
    injection_detected: bool = False
    jailbreak_detected: bool = False
    unsafe_instruction: bool = False
    scope_violation: bool = False
    pii_detections: Tuple[PIIDetection, ...] = ()
    blocked_reason: str = ""


@dataclass(frozen=True)
class IntermediateVerdict:
    """Result of intermediate guard check (citations + grounding)."""
    allowed: bool
    citation_results: Tuple[CitationResult, ...] = ()
    grounding_results: Tuple[GroundingResult, ...] = ()
    blocked_reason: str = ""


@dataclass(frozen=True)
class OutputVerdict:
    """Result of output guard check (PII re-scan + disclaimer + trust)."""
    allowed: bool
    sanitized_output: str = ""                     # output with PII masked
    disclaimer_present: bool = False
    blocked_reason: str = ""


@dataclass(frozen=True)
class VerificationContext:
    """Structured context passed to OutputGuard and TrustReport generator."""
    citations: Tuple[Citation, ...] = ()
    section_texts: Dict[str, str] = field(default_factory=dict)
    grounding_results: Tuple[GroundingResult, ...] = ()
    pii_detections: Tuple[PIIDetection, ...] = ()
    draft: Optional[Any] = None                    # Draft from domain


@dataclass(frozen=True)
class TrustScore:
    """Weighted trust score with per-dimension breakdown."""
    overall: float                                 # 0.0-1.0
    dimensions: Dict[str, float] = field(default_factory=dict)
    warnings: Tuple[str, ...] = ()
    risk_level: RiskLevel = RiskLevel.ROUTINE
