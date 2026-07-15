"""ShieldAI — Legal Trust Layer for NyayaBot.

Triple-checkpoint deterministic safety verification:
  1. InputGuard  — injection, jailbreak, PII, unsafe instructions
  2. IntermediateGuard — citation existence/integrity, claim grounding
  3. OutputGuard — PII re-scan, disclaimer enforcement, trust report

Depends on: packages/domain, packages/database (CorpusRepository only).
Zero dependency on: packages/ai, packages/rag, packages/workflow,
packages/api, packages/ui.
"""

from packages.shieldai.guards.input_guard import InputGuard, InputVerdict
from packages.shieldai.guards.intermediate_guard import IntermediateGuard, IntermediateVerdict
from packages.shieldai.guards.output_guard import OutputGuard, OutputVerdict
from packages.shieldai.trust.report import generate_trust_report
from packages.shieldai.errors import (
    ShieldError,
    InjectionDetectedError,
    JailbreakDetectedError,
    UnsafeInstructionError,
    ScopeViolationError,
    CitationNotFoundError,
    CitationIntegrityError,
    CitationExpiredError,
    UnsupportedClaimError,
    ContradictionError,
    PIIDetectedError,
    PolicyError,
    ToolAuthorityError,
    JurisdictionMismatchError,
)

__all__ = [
    # Guards
    "InputGuard", "InputVerdict",
    "IntermediateGuard", "IntermediateVerdict",
    "OutputGuard", "OutputVerdict",
    # Trust report
    "generate_trust_report",
    # Errors
    "ShieldError",
    "InjectionDetectedError",
    "JailbreakDetectedError",
    "UnsafeInstructionError",
    "ScopeViolationError",
    "CitationNotFoundError",
    "CitationIntegrityError",
    "CitationExpiredError",
    "UnsupportedClaimError",
    "ContradictionError",
    "PIIDetectedError",
    "PolicyError",
    "ToolAuthorityError",
    "JurisdictionMismatchError",
]
