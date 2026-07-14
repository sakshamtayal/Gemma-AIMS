class DomainException(Exception):
    """Base exception for all domain logic violations."""
    pass


class InvalidStateTransitionError(DomainException):
    """Raised when shifting the Case lifecycle to an unsupported or illegal state."""
    pass


class ConsentScopeViolation(DomainException):
    """Raised when an operation violates active user consent boundaries or the consent is expired."""
    pass


class InvalidFactOperationError(DomainException):
    """Raised when updating or confirming facts in ways that violate validation rules or provenance controls."""
    pass


class RevisionConflictError(DomainException):
    """Raised when an action is requested against an outdated Case aggregate revision."""
    pass


class PolicyBlockedError(DomainException):
    """Raised when an action is outright blocked by security, risk, or validation policies."""
    pass


class UnsupportedScopeError(DomainException):
    """Raised when an requested operation falls outside the verified domain/jurisdiction packs."""
    pass


class EvidenceQuarantinedError(DomainException):
    """Raised when attempting to read/reference quarantined or unparsed Evidence."""
    pass


class AuthorizationError(DomainException):
    """Raised when an actor is not authorized to perform a Case-mutating operation."""
    pass
