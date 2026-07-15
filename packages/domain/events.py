from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional, Dict, Any, Tuple
from packages.domain.value_objects import Provenance, VersionBundle

EVENT_SCHEMA_VERSION = "1.0.0"
MAX_SERIALIZED_SIZE_BYTES = 65536  # 64 KB limit per event for PII safety


@dataclass(frozen=True)
class CaseEvent:
    """Base category for all immutable outcome events broadcast from Case aggregate operations.
    
    Every event carries: schema version for compatibility, unique event_id for deduplication,
    serialized size limit for PII containment, and a redact() method for privacy.
    """
    event_id: str
    case_id: str
    revision: int
    correlation_id: str
    timestamp: datetime
    schema_version: str

    def redact(self) -> "CaseEvent":
        """Return a PII-safe copy of this event. Override in subclasses with sensitive fields."""
        return self

    def serialized_size(self) -> int:
        """Estimate serialized size. Events exceeding MAX_SERIALIZED_SIZE_BYTES must be chunked."""
        import json
        try:
            raw = json.dumps(self.__dict__, default=str)
            return len(raw.encode('utf-8'))
        except Exception:
            return 0

    def validate_size(self) -> None:
        """Raise ValueError if event exceeds serialization limit."""
        size = self.serialized_size()
        if size > MAX_SERIALIZED_SIZE_BYTES:
            raise ValueError(
                f"Event {self.event_id} serialized size {size} exceeds limit {MAX_SERIALIZED_SIZE_BYTES}"
            )


@dataclass(frozen=True)
class CaseCreated(CaseEvent):
    owner_id: str
    jurisdiction: str
    language: str
    retention_state: str

    def redact(self) -> "CaseEvent":
        return CaseCreated(
            event_id=self.event_id, case_id="[REDACTED]", revision=self.revision,
            correlation_id=self.correlation_id, timestamp=self.timestamp,
            schema_version=self.schema_version,
            owner_id="[REDACTED]", jurisdiction=self.jurisdiction,
            language=self.language, retention_state=self.retention_state
        )


@dataclass(frozen=True)
class StateTransitioned(CaseEvent):
    old_state: str
    new_state: str


@dataclass(frozen=True)
class FactRecorded(CaseEvent):
    fact_id: str
    value: str
    sensitivity: str
    provenance: Provenance

    def redact(self) -> "CaseEvent":
        # F3 (round 2): redact both the narrative value AND provenance source_id
        return FactRecorded(
            event_id=self.event_id, case_id=self.case_id, revision=self.revision,
            correlation_id=self.correlation_id, timestamp=self.timestamp,
            schema_version=self.schema_version,
            fact_id=self.fact_id, value="[REDACTED]", sensitivity=self.sensitivity,
            provenance=self.provenance.redacted()
        )


@dataclass(frozen=True)
class FactConfirmed(CaseEvent):
    fact_id: str
    provenance: Provenance

    def redact(self) -> "CaseEvent":
        # F3 (round 2): redact provenance source_id (was missing — leaked identity)
        return FactConfirmed(
            event_id=self.event_id, case_id=self.case_id, revision=self.revision,
            correlation_id=self.correlation_id, timestamp=self.timestamp,
            schema_version=self.schema_version,
            fact_id=self.fact_id, provenance=self.provenance.redacted()
        )


@dataclass(frozen=True)
class FactCorrected(CaseEvent):
    old_fact_id: str
    new_fact_id: str
    value: str
    provenance: Provenance

    def redact(self) -> "CaseEvent":
        # F3 (round 2): redact both value and provenance source_id
        return FactCorrected(
            event_id=self.event_id, case_id=self.case_id, revision=self.revision,
            correlation_id=self.correlation_id, timestamp=self.timestamp,
            schema_version=self.schema_version,
            old_fact_id=self.old_fact_id, new_fact_id=self.new_fact_id,
            value="[REDACTED]", provenance=self.provenance.redacted()
        )


@dataclass(frozen=True)
class FactContested(CaseEvent):
    fact_id: str
    provenance: Provenance

    def redact(self) -> "CaseEvent":
        return FactContested(
            event_id=self.event_id, case_id=self.case_id, revision=self.revision,
            correlation_id=self.correlation_id, timestamp=self.timestamp,
            schema_version=self.schema_version, fact_id=self.fact_id,
            provenance=self.provenance.redacted()
        )


@dataclass(frozen=True)
class FactDeleted(CaseEvent):
    fact_id: str


@dataclass(frozen=True)
class EvidenceAttached(CaseEvent):
    evidence_id: str
    integrity_hash: str
    origin: str
    access_scope: str


@dataclass(frozen=True)
class EvidenceQuarantined(CaseEvent):
    evidence_id: str
    reason: str


@dataclass(frozen=True)
class AuthorityRetrieved(CaseEvent):
    issue_id: str
    law_id: str
    citation_id: str


@dataclass(frozen=True)
class VerificationFailed(CaseEvent):
    target_id: str
    finding_id: str
    failures: Tuple[str, ...]

    def __post_init__(self) -> None:
        """Normalize caller input so a frozen event cannot retain a mutable list."""
        normalized = tuple(self.failures)
        if not all(isinstance(failure, str) for failure in normalized):
            raise TypeError("VerificationFailed.failures must contain only strings.")
        object.__setattr__(self, "failures", normalized)

    def redact(self) -> "CaseEvent":
        return VerificationFailed(
            event_id=self.event_id, case_id=self.case_id, revision=self.revision,
            correlation_id=self.correlation_id, timestamp=self.timestamp,
            schema_version=self.schema_version,
            target_id=self.target_id, finding_id=self.finding_id,
            failures=("[REDACTED]",) * len(self.failures)
        )


@dataclass(frozen=True)
class DraftApproved(CaseEvent):
    draft_id: str
    approver: str

    def redact(self) -> "CaseEvent":
        # F3 (round 2): approver is identity-bearing — redact it
        return DraftApproved(
            event_id=self.event_id, case_id=self.case_id, revision=self.revision,
            correlation_id=self.correlation_id, timestamp=self.timestamp,
            schema_version=self.schema_version,
            draft_id=self.draft_id, approver="[REDACTED]"
        )


@dataclass(frozen=True)
class ExportApproved(CaseEvent):
    """Citizen approval bound to one exact export artifact."""
    export_id: str
    artifact_digest: str
    approver: str

    def redact(self) -> "CaseEvent":
        return ExportApproved(
            event_id=self.event_id, case_id="[REDACTED]", revision=self.revision,
            correlation_id=self.correlation_id, timestamp=self.timestamp,
            schema_version=self.schema_version, export_id=self.export_id,
            artifact_digest=self.artifact_digest, approver="[REDACTED]"
        )


@dataclass(frozen=True)
class ConsentRevoked(CaseEvent):
    session_id: str
    purpose: str


@dataclass(frozen=True)
class CaseDeleted(CaseEvent):
    reason: str

    def redact(self) -> "CaseEvent":
        return CaseDeleted(
            event_id=self.event_id, case_id="[REDACTED]", revision=self.revision,
            correlation_id=self.correlation_id, timestamp=self.timestamp,
            schema_version=self.schema_version, reason="[REDACTED]"
        )
