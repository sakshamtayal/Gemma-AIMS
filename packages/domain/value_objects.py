from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Set, Optional, FrozenSet


class RiskLevel(str, Enum):
    ROUTINE = "routine"
    SENSITIVE = "sensitive"
    HIGH = "high"
    EMERGENCY = "emergency"


class ProvenanceSourceType(str, Enum):
    USER_ASSERTION = "user_assertion"
    USER_CONFIRMATION = "user_confirmation"
    DOCUMENT_EXTRACTION = "document_extraction"
    DETERMINISTIC_CALCULATION = "deterministic_calculation"
    AUTHORITY_SOURCE = "authority_source"
    MODEL_PROPOSAL = "model_proposal"


class FactStatus(str, Enum):
    PROPOSED = "proposed"
    UNKNOWN = "unknown"
    CONFIRMED = "confirmed"
    CORRECTED = "corrected"
    CONTESTED = "contested"
    DELETED = "deleted"


class EvidenceParserState(str, Enum):
    PENDING = "pending"
    PARSED = "parsed"
    QUARANTINED = "quarantined"


class DateCertainty(str, Enum):
    CERTAIN = "certain"
    APPROXIMATE = "approximate"
    ESTIMATED = "estimated"


class UserGoalStatus(str, Enum):
    ACTIVE = "active"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class LegalIssueStatus(str, Enum):
    CANDIDATE = "candidate"
    ACTIVE = "active"
    RULED_OUT = "ruled_out"


class VerificationState(str, Enum):
    PENDING = "pending"
    PASSED = "passed"
    FAILED = "failed"


class ApprovalState(str, Enum):
    DRAFT = "draft"
    APPROVED = "approved"


class CitationVerificationResult(str, Enum):
    VERIFIED = "verified"
    UNVERIFIED = "unverified"
    DISPUTED = "disputed"


class Sensitivity(str, Enum):
    STANDARD = "standard"
    SENSITIVE = "sensitive"
    RESTRICTED = "restricted"


class AccessScope(str, Enum):
    CASE_PRIVATE = "case_private"
    LEGAL_AID = "legal_aid"
    PUBLIC_RECORD = "public_record"


class RetentionState(str, Enum):
    STANDARD_3YR = "standard_3yr"
    EXTENDED_7YR = "extended_7yr"
    PERMANENT = "permanent"


class Jurisdiction(str, Enum):
    IN = "IN"
    IN_DL = "IN-DL"
    IN_MH = "IN-MH"
    IN_KA = "IN-KA"
    IN_TN = "IN-TN"
    IN_WB = "IN-WB"
    IN_GJ = "IN-GJ"
    IN_UP = "IN-UP"
    IN_RJ = "IN-RJ"


class ActorRole(str, Enum):
    OWNER = "owner"
    DELEGATED_CITIZEN = "delegated_citizen"
    LEGAL_AID_WORKER = "legal_aid_worker"
    MODEL = "model"
    SYSTEM = "system"


@dataclass(frozen=True)
class Actor:
    """Authorization identity for any Case-mutating operation.
    
    F1 (round 2): Actor is now an IDENTITY CLAIM only — not proof of
    delegation. Authorization for delegated roles is checked against
    DelegationGrant records held by the Case aggregate, not against
    a self-asserted delegated_by string.
    """
    actor_id: str
    role: ActorRole

    def __post_init__(self):
        if not self.actor_id.strip():
            raise ValueError("Actor.actor_id must not be empty.")


@dataclass(frozen=True)
class DelegationGrant:
    """Validated, revocable delegation granted by a Case owner.
    
    F1 (round 2): Replaces self-asserted Actor.delegated_by. The Case
    aggregate holds a tuple of DelegationGrant records; authorization
    for DELEGATED_CITIZEN actors checks these grants by ID, not by
    a string the actor itself supplied.
    
    A grant records: who is delegated (delegatee_id), by whom (delegated_by_owner),
    for what scope (e.g., 'confirm_facts'), whether revoked, and expiry.
    """
    grant_id: str
    delegatee_id: str
    delegated_by_owner: str
    scope: str  # e.g., "confirm_facts"
    granted_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    expires_at: Optional[datetime] = None
    revoked: bool = False

    def __post_init__(self):
        if not self.grant_id.strip():
            raise ValueError("DelegationGrant.grant_id must not be empty.")
        if not self.delegatee_id.strip():
            raise ValueError("DelegationGrant.delegatee_id must not be empty.")
        if not self.delegated_by_owner.strip():
            raise ValueError("DelegationGrant.delegated_by_owner must not be empty.")
        if not self.scope.strip():
            raise ValueError("DelegationGrant.scope must not be empty.")

    def is_active(self, at_time: Optional[datetime] = None) -> bool:
        """True if not revoked and not expired."""
        if self.revoked:
            return False
        if self.expires_at is None:
            return True
        ref = at_time or datetime.now(timezone.utc)
        if self.expires_at.tzinfo is not None and ref.tzinfo is None:
            ref = ref.astimezone(self.expires_at.tzinfo)
        elif self.expires_at.tzinfo is None and ref.tzinfo is not None:
            ref = ref.replace(tzinfo=None)
        return ref < self.expires_at


@dataclass(frozen=True)
class Provenance:
    """Provenance tracking for data assertions, models, and evidence.
    
    Must specify one of the valid sources.
    """
    source_type: ProvenanceSourceType
    source_id: str   # Reference ID (e.g., user ID, document UUID, or model version string)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __post_init__(self):
        if not self.source_id.strip():
            raise ValueError("Provenance source_id must not be empty.")

    def redacted(self) -> "Provenance":
        """F3 (round 2): Return a copy with source_id replaced by [REDACTED].
        Used by event redact() methods to prevent identity leakage."""
        return Provenance(
            source_type=self.source_type,
            source_id="[REDACTED]",
            timestamp=self.timestamp
        )


@dataclass(frozen=True)
class VersionBundle:
    """Combines version indices for components across the stack to ensure system tracing."""
    application: str
    workflow: str
    policy: str
    model: str
    corpus: str
    template: str
    verifier: str

    def __post_init__(self):
        # Validate that no component is blank
        for field_name, value in self.__dict__.items():
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"VersionBundle component '{field_name}' must be a non-empty string.")


@dataclass(frozen=True)
class ConsentGrant:
    """Granular permissions granted by the citizen."""
    purpose: str
    permitted_data_classes: FrozenSet[str]
    destination: str
    expiry: datetime
    revoked: bool = False

    def __post_init__(self):
        # Normalize mutable set to FrozenSet (F5: runtime immutability)
        if not isinstance(self.permitted_data_classes, frozenset):
            object.__setattr__(self, 'permitted_data_classes', frozenset(self.permitted_data_classes))
        if not self.purpose.strip():
            raise ValueError("ConsentGrant.purpose must not be empty.")
        if not self.destination.strip():
            raise ValueError("ConsentGrant.destination must not be empty.")

    def is_valid(self, at_time: Optional[datetime] = None) -> bool:
        """Returns True if the consent is not revoked and not expired."""
        if self.revoked:
            return False
        ref_time = at_time or datetime.now(timezone.utc)
        # Ensure comparability if expiry has tzinfo
        if self.expiry.tzinfo is not None and ref_time.tzinfo is None:
            ref_time = ref_time.astimezone(self.expiry.tzinfo)
        elif self.expiry.tzinfo is None and ref_time.tzinfo is not None:
            ref_time = ref_time.replace(tzinfo=None)
        return ref_time < self.expiry


@dataclass(frozen=True)
class AuthorityAnchor:
    """Precise legal anchor inside a stable corpus collection."""
    source_collection: str        # e.g., "Constitution", "IPC", "CivilProcedureCode"
    version_id: str               # stable release version of the corpus
    section: str                  # section identifier (e.g., "Section 302")
    paragraph: Optional[str] = None
    page: Optional[int] = None

    def __post_init__(self):
        if not self.source_collection.strip():
            raise ValueError("AuthorityAnchor source_collection must be specified.")
        if not self.version_id.strip():
            raise ValueError("AuthorityAnchor version_id must be specified.")
        if not self.section.strip():
            raise ValueError("AuthorityAnchor section must be specified.")
