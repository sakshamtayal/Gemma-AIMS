"""ShieldAI exception hierarchy.

All ShieldAI errors inherit from ShieldError. Guards, citation checks,
grounding validation, and policy enforcement each have their own branch.
"""


class ShieldError(Exception):
    """Base exception for all ShieldAI errors."""


# ── Guard errors ─────────────────────────────────────────────────────────

class GuardError(ShieldError):
    """Raised by input/intermediate/output guards on safety violations."""


class InjectionDetectedError(GuardError):
    """Prompt injection or jailbreak attempt detected in user input."""


class JailbreakDetectedError(GuardError):
    """Jailbreak pattern detected (refusal inversion, boundary bypass, etc.)."""


class UnsafeInstructionError(GuardError):
    """Unsafe instruction detected (irreversible actions, authority escalation)."""


class ScopeViolationError(GuardError):
    """Query exceeds legal scope, jurisdiction, or authorized case domain."""


class PIIDetectedError(GuardError):
    """Unmasked PII detected in output that should have been sanitized."""


# ── Citation errors ──────────────────────────────────────────────────────

class CitationError(ShieldError):
    """Base for citation validation failures."""


class CitationNotFoundError(CitationError):
    """Statute/section does not exist in the legal corpus."""


class CitationIntegrityError(CitationError):
    """Citation fails jurisdiction, date, or format integrity checks."""


class CitationExpiredError(CitationError):
    """Citation references an authority version outside its effective period."""


# ── Grounding errors ─────────────────────────────────────────────────────

class GroundingError(ShieldError):
    """Base for claim grounding failures."""


class UnsupportedClaimError(GroundingError):
    """A material claim lacks supporting citation or factual basis."""


class ContradictionError(GroundingError):
    """Two claims within the same context contradict each other."""


# ── Policy errors ────────────────────────────────────────────────────────

class PolicyError(ShieldError):
    """Policy engine evaluation failure."""


class ToolAuthorityError(PolicyError):
    """Requested tool/capability is not authorized for this case context."""


class JurisdictionMismatchError(PolicyError):
    """Case jurisdiction does not match policy pack jurisdiction."""
