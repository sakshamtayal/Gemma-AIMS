from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List, Any, Optional, Set, Tuple, Mapping
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from packages.domain.value_objects import (
    Provenance, VersionBundle, ConsentGrant, AuthorityAnchor, RiskLevel,
    ProvenanceSourceType, FactStatus, EvidenceParserState, DateCertainty,
    UserGoalStatus, LegalIssueStatus, VerificationState, ApprovalState,
    CitationVerificationResult, Sensitivity, AccessScope, RetentionState,
    Jurisdiction, Actor, ActorRole, DelegationGrant
)
from packages.domain.lifecycle import CaseState, CaseLifecycle
from packages.domain.exceptions import (
    InvalidStateTransitionError,
    ConsentScopeViolation,
    InvalidFactOperationError,
    RevisionConflictError,
    EvidenceQuarantinedError,
    AuthorizationError
)
from packages.domain.events import (
    CaseEvent, CaseCreated, StateTransitioned, FactRecorded, FactConfirmed,
    FactCorrected, FactContested, FactDeleted, EvidenceAttached, EvidenceQuarantined,
    CaseDeleted, ExportApproved, EVENT_SCHEMA_VERSION,
    MAX_SERIALIZED_SIZE_BYTES
)
from packages.domain.immutability import freeze_mapping


@dataclass(frozen=True, eq=False)
class UserGoal:
    """Desired outcome stated by the citizen. Never silently rewritten."""
    id: str
    source_text: str
    language: str
    intent: str
    status: UserGoalStatus

    def __eq__(self, other):
        if not isinstance(other, UserGoal):
            return NotImplemented
        return self.id == other.id

    def __hash__(self):
        return hash(self.id)


@dataclass(frozen=True, eq=False)
class Fact:
    """An atomic assertion relevant to the Case. Immutable; corrections create new facts."""
    id: str
    value: str
    sensitivity: Sensitivity
    provenance: Provenance
    status: FactStatus
    confidence: float

    def __post_init__(self):
        if not self.id.strip():
            raise ValueError("Fact.id must not be empty.")
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("Fact.confidence must be in [0.0, 1.0].")

    def __eq__(self, other):
        if not isinstance(other, Fact):
            return NotImplemented
        return self.id == other.id

    def __hash__(self):
        return hash(self.id)


@dataclass(frozen=True, eq=False)
class Evidence:
    """User-provided or public artifact supporting facts. Immutable."""
    id: str
    integrity_hash: str
    origin: str
    access_scope: AccessScope
    parser_state: EvidenceParserState

    def __post_init__(self):
        if not self.id.strip():
            raise ValueError("Evidence.id must not be empty.")
        if not self.integrity_hash.strip():
            raise ValueError("Evidence.integrity_hash must not be empty.")

    def __eq__(self, other):
        if not isinstance(other, Evidence):
            return NotImplemented
        return self.id == other.id

    def __hash__(self):
        return hash(self.id)


@dataclass(frozen=True, eq=False)
class Citation:
    """Stable support link from a proposition to an authority anchor."""
    id: str
    anchor: AuthorityAnchor
    verification_result: CitationVerificationResult

    def __eq__(self, other):
        if not isinstance(other, Citation):
            return NotImplemented
        return self.id == other.id

    def __hash__(self):
        return hash(self.id)


@dataclass(frozen=True, eq=False)
class ApplicableLaw:
    """Authority considered for a Case."""
    id: str
    authority_version: str
    effective_period_start: datetime
    effective_period_end: Optional[datetime]
    applicability_rationale: str
    citations: Tuple[Citation, ...] = field(default_factory=tuple)

    def __eq__(self, other):
        if not isinstance(other, ApplicableLaw):
            return NotImplemented
        return self.id == other.id

    def __hash__(self):
        return hash(self.id)


@dataclass(frozen=True, eq=False)
class LegalIssue:
    """Candidate legal/process classification."""
    id: str
    jurisdiction: Jurisdiction
    timeframe: str
    status: LegalIssueStatus
    alternative_classifications: Tuple[str, ...] = field(default_factory=tuple)
    considered_laws: Tuple[ApplicableLaw, ...] = field(default_factory=tuple)

    def __eq__(self, other):
        if not isinstance(other, LegalIssue):
            return NotImplemented
        return self.id == other.id

    def __hash__(self):
        return hash(self.id)


@dataclass(frozen=True, eq=False)
class Strategy:
    """User-reviewable options and next actions. Never an autonomous order."""
    id: str
    assumptions: Tuple[str, ...]
    dependencies: Tuple[str, ...]
    action_risk: RiskLevel
    citations: Tuple[Citation, ...] = field(default_factory=tuple)

    def __eq__(self, other):
        if not isinstance(other, Strategy):
            return NotImplemented
        return self.id == other.id

    def __hash__(self):
        return hash(self.id)


@dataclass(frozen=True, eq=False)
class Draft:
    """Template-derived artifact. Immutable.
    
    fact_bindings is recursively frozen on construction so nested values
    cannot be mutated outside the aggregate.

    draft_type, title, content are extended fields used by the API layer to
    store the AI-generated document text alongside the structural template
    metadata. They default to empty strings so that existing domain code
    that does not supply them continues to work unchanged.
    """
    id: str
    template_version: str
    verification_state: VerificationState
    approval_state: ApprovalState
    fact_bindings: Mapping[str, Any] = field(default_factory=dict)
    placeholders: Tuple[str, ...] = field(default_factory=tuple)
    # Extended fields for AI-generated document content
    draft_type: str = ""
    title: str = ""
    content: str = ""

    def __post_init__(self):
        if not self.id.strip():
            raise ValueError("Draft.id must not be empty.")
        object.__setattr__(self, "fact_bindings", freeze_mapping(self.fact_bindings))

    def __eq__(self, other):
        if not isinstance(other, Draft):
            return NotImplemented
        return self.id == other.id

    def __hash__(self):
        return hash(self.id)


@dataclass(frozen=True, eq=False)
class TimelineEvent:
    """Ordered Case events/deadlines. Immutable.
    
    computation_inputs is recursively frozen on construction.
    """
    id: str
    source: str
    date_certainty: DateCertainty
    timezone: str
    event_date: datetime
    computation_inputs: Mapping[str, Any] = field(default_factory=dict)

    def __eq__(self, other):
        if not isinstance(other, TimelineEvent):
            return NotImplemented
        return self.id == other.id

    def __hash__(self):
        return hash(self.id)

    def __post_init__(self):
        if not self.timezone.strip():
            raise ValueError("TimelineEvent.timezone must not be empty.")
        try:
            ZoneInfo(self.timezone)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"TimelineEvent.timezone must be a valid IANA timezone: {self.timezone}") from exc
        object.__setattr__(self, "computation_inputs", freeze_mapping(self.computation_inputs))


@dataclass(frozen=True, eq=False)
class TrustReport:
    """Assurance findings for an artifact or strategy."""
    id: str
    coverage: str
    freshness: datetime
    fact_completeness: str
    privacy: str
    risk: RiskLevel
    limitations: Tuple[str, ...] = field(default_factory=tuple)

    def __eq__(self, other):
        if not isinstance(other, TrustReport):
            return NotImplemented
        return self.id == other.id

    def __hash__(self):
        return hash(self.id)


@dataclass(frozen=True, eq=False)
class Session:
    """Time-bounded authenticated interaction context. Immutable."""
    id: str
    actor: str
    case_scope: str
    consent: ConsentGrant
    expiry: datetime
    anti_replay_state: str

    def __eq__(self, other):
        if not isinstance(other, Session):
            return NotImplemented
        return self.id == other.id

    def __hash__(self):
        return hash(self.id)

    def check_valid_and_consent(self, action_data_classes: Set[str]) -> None:
        if datetime.now(timezone.utc) >= self.expiry:
            raise ConsentScopeViolation("Session has expired.")
        if not self.consent.is_valid():
            raise ConsentScopeViolation("Active session ConsentGrant has expired or been revoked.")
        missing = action_data_classes - self.consent.permitted_data_classes
        if missing:
            raise ConsentScopeViolation(f"Consent is missing for data class(es): {missing}")


@dataclass(frozen=True, eq=False)
class AuditEvent:
    """Redacted append-only execution record. Immutable."""
    id: str
    action: str
    actor: str
    component_versions: VersionBundle
    policy_result: str
    correlation_id: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __eq__(self, other):
        if not isinstance(other, AuditEvent):
            return NotImplemented
        return self.id == other.id

    def __hash__(self):
        return hash(self.id)


@dataclass(frozen=True)
class QuarantineOutcome:
    """Result of attempting to attach quarantined Evidence. 
    Evidence is recorded for audit but blocked from use."""
    evidence_id: str
    recorded: bool
    reason: str
    case_revision: int

    @property
    def is_quarantined(self) -> bool:
        return "quarantined" in self.reason.lower()


@dataclass(frozen=True, eq=False)
class Case:
    """The transactional aggregate root and security authorization boundary.
    
    Externally immutable: id, owner, jurisdiction, state, revision cannot be
    mutated by callers. Internal mutations happen through guarded methods
    using object.__setattr__.
    """
    id: str
    owner: str
    jurisdiction: Jurisdiction
    language: str
    retention_state: RetentionState
    state: CaseState = CaseState.OPEN
    revision: int = 1
    _deleted: bool = field(default=False, init=False, repr=False)
    
    _goals: Tuple[UserGoal, ...] = field(default_factory=tuple)
    _facts: Tuple[Fact, ...] = field(default_factory=tuple)
    _evidence: Tuple[Evidence, ...] = field(default_factory=tuple)
    _issues: Tuple[LegalIssue, ...] = field(default_factory=tuple)
    _strategies: Tuple[Strategy, ...] = field(default_factory=tuple)
    _timeline: Tuple[TimelineEvent, ...] = field(default_factory=tuple)
    _drafts: Tuple[Draft, ...] = field(default_factory=tuple)
    _trust_reports: Tuple[TrustReport, ...] = field(default_factory=tuple)
    _audit_trail: Tuple[AuditEvent, ...] = field(default_factory=tuple)
    _domain_events: Tuple[CaseEvent, ...] = field(default_factory=tuple, repr=False)
    # F1 (round 2): Case holds validated, revocable DelegationGrant records.
    # Authorization for DELEGATED_CITIZEN actors checks these grants by ID,
    # not a self-asserted delegated_by string on the Actor.
    _delegation_grants: Tuple[DelegationGrant, ...] = field(default_factory=tuple, repr=False)

    def __post_init__(self):
        # F7: Emit CaseCreated on construction
        if not self.id.strip():
            raise ValueError("Case.id must not be empty.")
        if not self.owner.strip():
            raise ValueError("Case.owner must not be empty.")
        # Emit CaseCreated event (revision stays at initial value)
        import uuid
        event = CaseCreated(
            event_id=str(uuid.uuid4()),
            case_id=self.id,
            revision=self.revision,
            correlation_id=f"case-created-{self.id}",
            timestamp=datetime.now(timezone.utc),
            schema_version=EVENT_SCHEMA_VERSION,
            owner_id=self.owner,
            jurisdiction=self.jurisdiction.value,
            language=self.language,
            retention_state=self.retention_state.value
        )
        object.__setattr__(self, '_domain_events', (event,))

    def __eq__(self, other):
        if not isinstance(other, Case):
            return NotImplemented
        return self.id == other.id

    def __hash__(self):
        return hash(self.id)

    @property
    def goals(self) -> List[UserGoal]: return list(self._goals)
    @property
    def facts(self) -> List[Fact]: return list(self._facts)
    @property
    def evidence(self) -> List[Evidence]: return list(self._evidence)
    @property
    def issues(self) -> List[LegalIssue]: return list(self._issues)
    @property
    def strategies(self) -> List[Strategy]: return list(self._strategies)
    @property
    def timeline(self) -> List[TimelineEvent]: return list(self._timeline)
    @property
    def drafts(self) -> List[Draft]: return list(self._drafts)
    @property
    def trust_reports(self) -> List[TrustReport]: return list(self._trust_reports)
    @property
    def audit_trail(self) -> List[AuditEvent]: return list(self._audit_trail)
    @property
    def is_deleted(self) -> bool: return self._deleted
    def _emit_event(self, event_cls, **kwargs) -> None:
        """Emit a domain event with auto-generated event_id, schema version,
        enforced size validation, and PII redaction on broadcast.
        
        F3: Events are validated for size limit before append. The raw event
        is stored internally; redact() is called when events are exported/
        broadcast outside the aggregate (via domain_events property which
        returns redacted copies).
        """
        import uuid
        event = event_cls(
            event_id=str(uuid.uuid4()),
            case_id=self.id,
            revision=self.revision,
            correlation_id=kwargs.pop('correlation_id'),
            timestamp=kwargs.pop('timestamp', datetime.now(timezone.utc)),
            schema_version=EVENT_SCHEMA_VERSION,
            **kwargs
        )
        # F3: Enforce size limit at publication time
        event.validate_size()
        self._append_domain_event(event)

    @property
    def audit_trail(self) -> List[AuditEvent]: return list(self._audit_trail)

    @property
    def domain_events(self) -> List[CaseEvent]:
        """F3: Returns REDACTED copies of events for external consumption.
        Internal raw events stay inside the aggregate."""
        return [e.redact() for e in self._domain_events]

    @property
    def raw_domain_events(self) -> List[CaseEvent]:
        """Internal access to raw (unredacted) events. Use only inside the
        aggregate or trusted persistence layer."""
        return list(self._domain_events)

    @property
    def delegation_grants(self) -> List[DelegationGrant]:
        """Active and revoked grants (read-only view)."""
        return list(self._delegation_grants)

    def register_delegation(self, grant: DelegationGrant, expected_revision: int,
                            actor: Actor, versions: VersionBundle,
                            correlation_id: str, audit_id: str) -> None:
        """Register a delegation grant. Only the Case owner may register.
        
        F1 (round 2): Delegation is granted BY the owner TO a delegatee,
        recorded on the Case. The actor claiming DELEGATED_CITIZEN must
        match a grant recorded here — not a self-asserted string.
        """
        if actor.role != ActorRole.OWNER or actor.actor_id != self.owner:
            raise AuthorizationError(
                f"Only the Case owner may register delegations. "
                f"Actor '{actor.actor_id}' (role={actor.role.value}) is not the owner."
            )
        if grant.delegated_by_owner != self.owner:
            raise AuthorizationError(
                f"DelegationGrant.delegated_by_owner must be the Case owner '{self.owner}', "
                f"got '{grant.delegated_by_owner}'."
            )
        self.validate_revision_for_action(expected_revision)
        if any(g.grant_id == grant.grant_id for g in self._delegation_grants):
            raise InvalidFactOperationError(
                f"DelegationGrant '{grant.grant_id}' already exists."
            )
        object.__setattr__(self, '_delegation_grants', self._delegation_grants + (grant,))
        object.__setattr__(self, 'revision', self.revision + 1)
        self._append_audit_event(
            AuditEvent(
                id=audit_id, action="register_delegation", actor=actor.actor_id,
                component_versions=versions,
                policy_result=f"delegation_granted_{grant.grant_id}_to_{grant.delegatee_id}",
                correlation_id=correlation_id
            )
        )

    def revoke_delegation(self, grant_id: str, expected_revision: int,
                          actor: Actor, versions: VersionBundle,
                          correlation_id: str, audit_id: str) -> None:
        """Revoke a delegation grant. Only the Case owner may revoke."""
        if actor.role != ActorRole.OWNER or actor.actor_id != self.owner:
            raise AuthorizationError(
                f"Only the Case owner may revoke delegations."
            )
        self.validate_revision_for_action(expected_revision)
        for i, g in enumerate(self._delegation_grants):
            if g.grant_id == grant_id:
                revoked = DelegationGrant(
                    grant_id=g.grant_id, delegatee_id=g.delegatee_id,
                    delegated_by_owner=g.delegated_by_owner, scope=g.scope,
                    granted_at=g.granted_at, expires_at=g.expires_at, revoked=True
                )
                grants = list(self._delegation_grants)
                grants[i] = revoked
                object.__setattr__(self, '_delegation_grants', tuple(grants))
                object.__setattr__(self, 'revision', self.revision + 1)
                self._append_audit_event(
                    AuditEvent(
                        id=audit_id, action="revoke_delegation", actor=actor.actor_id,
                        component_versions=versions,
                        policy_result=f"delegation_revoked_{grant_id}",
                        correlation_id=correlation_id
                    )
                )
                return
        raise InvalidFactOperationError(f"DelegationGrant '{grant_id}' not found")

    def _is_authorized_to_confirm(self, actor: Actor) -> bool:
        """F1 (round 2): Authorization check against registered grants.
        
        OWNER: matches Case.owner.
        DELEGATED_CITIZEN: must match an active DelegationGrant recorded
            on this Case with scope='confirm_facts'.
        Other roles: never authorized.
        """
        if actor.role == ActorRole.OWNER and actor.actor_id == self.owner:
            return True
        if actor.role == ActorRole.DELEGATED_CITIZEN:
            for g in self._delegation_grants:
                if (g.delegatee_id == actor.actor_id
                        and g.scope == "confirm_facts"
                        and g.is_active()):
                    return True
        return False

    def _append_goal(self, goal: UserGoal) -> None:
        object.__setattr__(self, '_goals', self._goals + (goal,))
    def _append_fact(self, fact: Fact) -> None:
        object.__setattr__(self, '_facts', self._facts + (fact,))
    def _append_evidence(self, ev: Evidence) -> None:
        object.__setattr__(self, '_evidence', self._evidence + (ev,))
    def _append_issue(self, issue: LegalIssue) -> None:
        object.__setattr__(self, '_issues', self._issues + (issue,))
    def _append_strategy(self, strategy: Strategy) -> None:
        object.__setattr__(self, '_strategies', self._strategies + (strategy,))
    def _append_timeline(self, event: TimelineEvent) -> None:
        object.__setattr__(self, '_timeline', self._timeline + (event,))
    def _append_draft(self, draft: Draft) -> None:
        object.__setattr__(self, '_drafts', self._drafts + (draft,))
    def _append_trust_report(self, report: TrustReport) -> None:
        object.__setattr__(self, '_trust_reports', self._trust_reports + (report,))
    def _append_audit_event(self, event: AuditEvent) -> None:
        object.__setattr__(self, '_audit_trail', self._audit_trail + (event,))
    def _append_domain_event(self, event: CaseEvent) -> None:
        object.__setattr__(self, '_domain_events', self._domain_events + (event,))
    def _replace_fact(self, index: int, new_fact: Fact) -> None:
        facts_list = list(self._facts)
        facts_list[index] = new_fact
        object.__setattr__(self, '_facts', tuple(facts_list))

    def validate_revision_for_action(self, expected_revision: int) -> None:
        if self._deleted:
            raise InvalidFactOperationError("Case has been deleted and cannot be changed.")
        if self.revision != expected_revision:
            raise RevisionConflictError(
                f"Case revision mismatch. Current: {self.revision}, Expected: {expected_revision}"
            )

    def transition_to(self, action_name: str, actor_id: str, next_state: CaseState, 
                      versions: VersionBundle, correlation_id: str, audit_id: str,
                      expected_revision: int) -> None:
        """Safely shifts the aggregate state. Requires expected_revision for concurrency control."""
        self.validate_revision_for_action(expected_revision)
        CaseLifecycle.validate_transition(self.state, next_state)
        
        old_state = self.state
        object.__setattr__(self, 'state', next_state)
        object.__setattr__(self, 'revision', self.revision + 1)
        
        self._emit_event(StateTransitioned,
            correlation_id=correlation_id, timestamp=datetime.now(timezone.utc),
            old_state=old_state.value, new_state=next_state.value
        )
        
        self._append_audit_event(
            AuditEvent(
                id=audit_id, action=f"transition_{action_name}", actor=actor_id,
                component_versions=versions,
                policy_result=f"transitioned_{old_state.value}_to_{next_state.value}",
                correlation_id=correlation_id
            )
        )

    def record_fact(self, fact: Fact, expected_revision: int, actor_id: str, 
                    versions: VersionBundle, correlation_id: str, audit_id: str) -> None:
        """Records a new Fact. AI creates proposals only, never confirmed facts."""
        self.validate_revision_for_action(expected_revision)
        
        if fact.status not in (FactStatus.PROPOSED, FactStatus.UNKNOWN):
            raise InvalidFactOperationError(
                "Facts must be recorded as proposed or unknown, "
                f"got {fact.status.value}"
            )
        
        self._append_fact(fact)
        object.__setattr__(self, 'revision', self.revision + 1)
        
        self._emit_event(FactRecorded,
            correlation_id=correlation_id, timestamp=datetime.now(timezone.utc),
            fact_id=fact.id, value=fact.value, sensitivity=fact.sensitivity,
            provenance=fact.provenance
        )
        
        self._append_audit_event(
            AuditEvent(
                id=audit_id, action="record_fact", actor=actor_id,
                component_versions=versions, policy_result=f"fact_recorded_{fact.id}",
                correlation_id=correlation_id
            )
        )

    def confirm_fact(self, fact_id: str, expected_revision: int, actor: Actor,
                     versions: VersionBundle, correlation_id: str, audit_id: str) -> None:
        """Confirms a previously proposed fact.
        
        F2: Only the Case owner or an explicitly delegated citizen may confirm
        facts. The Actor value object carries role + identity; the domain guard
        enforces authorization before mutation.
        """
        # F2/F1 (round 2): Authorization guard — owner or delegated citizen
        # with a registered, active DelegationGrant may confirm facts.
        if not self._is_authorized_to_confirm(actor):
            raise AuthorizationError(
                f"Actor '{actor.actor_id}' (role={actor.role.value}) is not authorized "
                f"to confirm facts on Case owned by '{self.owner}'."
            )
        
        self.validate_revision_for_action(expected_revision)
        
        for i, f in enumerate(self._facts):
            if f.id == fact_id:
                if f.status != FactStatus.PROPOSED:
                    raise InvalidFactOperationError(
                        f"Only proposed facts can be confirmed, got {f.status.value}"
                    )
                
                confirmed = Fact(
                    id=f.id, value=f.value, sensitivity=f.sensitivity,
                    provenance=Provenance(
                        source_type=ProvenanceSourceType.USER_CONFIRMATION,
                        source_id=actor.actor_id, timestamp=datetime.now(timezone.utc)
                    ),
                    status=FactStatus.CONFIRMED, confidence=f.confidence
                )
                self._replace_fact(i, confirmed)
                object.__setattr__(self, 'revision', self.revision + 1)
                
                self._emit_event(FactConfirmed,
                    correlation_id=correlation_id, timestamp=datetime.now(timezone.utc),
                    fact_id=fact_id, provenance=confirmed.provenance
                )
                
                self._append_audit_event(
                    AuditEvent(
                        id=audit_id, action="confirm_fact", actor=actor.actor_id,
                        component_versions=versions, policy_result=f"fact_confirmed_{fact_id}",
                        correlation_id=correlation_id
                    )
                )
                return
        
        raise InvalidFactOperationError(f"Fact {fact_id} not found")
    
    def correct_fact(self, old_fact_id: str, new_fact: Fact, expected_revision: int,
                     actor_id: str, versions: VersionBundle, correlation_id: str,
                     audit_id: str) -> None:
        """Corrects a fact with immutable lineage. Old fact marked corrected, new appended."""
        self.validate_revision_for_action(expected_revision)
        
        if new_fact.id == old_fact_id:
            raise InvalidFactOperationError("Corrected fact must have a different ID")
        if any(f.id == new_fact.id for f in self._facts):
            raise InvalidFactOperationError(f"Fact {new_fact.id} already exists")
        
        for i, f in enumerate(self._facts):
            if f.id == old_fact_id:
                if f.status in (FactStatus.CORRECTED, FactStatus.DELETED):
                    raise InvalidFactOperationError(
                        f"Fact {old_fact_id} cannot be corrected from {f.status.value}"
                    )
                deprecated = Fact(
                    id=f.id, value=f.value, sensitivity=f.sensitivity,
                    provenance=f.provenance, status=FactStatus.CORRECTED, confidence=f.confidence
                )
                self._replace_fact(i, deprecated)
                break
        else:
            raise InvalidFactOperationError(f"Fact {old_fact_id} not found")
        
        if new_fact.status not in (FactStatus.PROPOSED, FactStatus.CONFIRMED):
            raise InvalidFactOperationError(
                f"Corrected fact must be proposed or confirmed, got {new_fact.status.value}"
            )
        self._append_fact(new_fact)
        object.__setattr__(self, 'revision', self.revision + 1)
        
        self._emit_event(FactCorrected,
            correlation_id=correlation_id, timestamp=datetime.now(timezone.utc),
            old_fact_id=old_fact_id, new_fact_id=new_fact.id,
            value=new_fact.value, provenance=new_fact.provenance
        )
        
        self._append_audit_event(
            AuditEvent(
                id=audit_id, action="correct_fact", actor=actor_id,
                component_versions=versions,
                policy_result=f"fact_corrected_{old_fact_id}_to_{new_fact.id}",
                correlation_id=correlation_id
            )
        )

    def contest_fact(self, fact_id: str, expected_revision: int, actor: Actor,
                     versions: VersionBundle, correlation_id: str, audit_id: str) -> None:
        """Mark a fact disputed while preserving its value and provenance."""
        if not self._is_authorized_to_confirm(actor):
            raise AuthorizationError(f"Actor '{actor.actor_id}' is not authorized to contest facts.")
        self.validate_revision_for_action(expected_revision)
        for i, fact in enumerate(self._facts):
            if fact.id != fact_id:
                continue
            if fact.status in (FactStatus.CORRECTED, FactStatus.DELETED, FactStatus.CONTESTED):
                raise InvalidFactOperationError(
                    f"Fact {fact_id} cannot be contested from {fact.status.value}"
                )
            contested = Fact(
                id=fact.id, value=fact.value, sensitivity=fact.sensitivity,
                provenance=Provenance(
                    source_type=ProvenanceSourceType.USER_CONFIRMATION,
                    source_id=actor.actor_id,
                    timestamp=datetime.now(timezone.utc),
                ),
                status=FactStatus.CONTESTED, confidence=fact.confidence,
            )
            self._replace_fact(i, contested)
            object.__setattr__(self, "revision", self.revision + 1)
            self._emit_event(
                FactContested, correlation_id=correlation_id,
                fact_id=fact_id, provenance=contested.provenance,
            )
            self._append_audit_event(AuditEvent(
                id=audit_id, action="contest_fact", actor=actor.actor_id,
                component_versions=versions, policy_result=f"fact_contested_{fact_id}",
                correlation_id=correlation_id,
            ))
            return
        raise InvalidFactOperationError(f"Fact {fact_id} not found")

    def delete_fact(self, fact_id: str, expected_revision: int, actor: Actor,
                    versions: VersionBundle, correlation_id: str, audit_id: str) -> None:
        """Tombstone a fact without removing its audit history or lineage."""
        if not self._is_authorized_to_confirm(actor):
            raise AuthorizationError(f"Actor '{actor.actor_id}' is not authorized to delete facts.")
        self.validate_revision_for_action(expected_revision)
        for i, fact in enumerate(self._facts):
            if fact.id != fact_id:
                continue
            if fact.status == FactStatus.DELETED:
                raise InvalidFactOperationError(f"Fact {fact_id} is already deleted")
            deleted = Fact(
                id=fact.id, value=fact.value, sensitivity=fact.sensitivity,
                provenance=fact.provenance, status=FactStatus.DELETED,
                confidence=fact.confidence,
            )
            self._replace_fact(i, deleted)
            object.__setattr__(self, "revision", self.revision + 1)
            self._emit_event(FactDeleted, correlation_id=correlation_id, fact_id=fact_id)
            self._append_audit_event(AuditEvent(
                id=audit_id, action="delete_fact", actor=actor.actor_id,
                component_versions=versions, policy_result=f"fact_deleted_{fact_id}",
                correlation_id=correlation_id,
            ))
            return
        raise InvalidFactOperationError(f"Fact {fact_id} not found")

    def delete_case(self, reason: str, expected_revision: int, actor: Actor,
                    versions: VersionBundle, correlation_id: str, audit_id: str) -> None:
        """Record an irreversible deletion request for repository enforcement.

        The aggregate creates the auditable tombstone. The repository owns
        cryptographic erasure and removal of stored artifacts after this event.
        """
        if actor.role != ActorRole.OWNER or actor.actor_id != self.owner:
            raise AuthorizationError("Only the Case owner may delete the Case.")
        if not reason.strip():
            raise ValueError("Case deletion requires a non-empty reason.")
        self.validate_revision_for_action(expected_revision)
        object.__setattr__(self, "_deleted", True)
        object.__setattr__(self, "revision", self.revision + 1)
        self._emit_event(CaseDeleted, correlation_id=correlation_id, reason=reason)
        self._append_audit_event(AuditEvent(
            id=audit_id, action="delete_case", actor=actor.actor_id,
            component_versions=versions, policy_result="case_deletion_requested",
            correlation_id=correlation_id,
        ))

    def approve_export(self, export_id: str, artifact_digest: str, expected_revision: int,
                       actor: Actor, versions: VersionBundle, correlation_id: str,
                       audit_id: str) -> None:
        """Authorize release of one previously generated, immutable export artifact.

        Export construction, encryption, and delivery belong to the repository
        and workflow layers. The aggregate only records citizen approval bound
        to the artifact's digest; a changed export requires fresh approval.
        """
        if actor.role != ActorRole.OWNER or actor.actor_id != self.owner:
            raise AuthorizationError("Only the Case owner may approve an export.")
        if not export_id.strip():
            raise ValueError("Export approval requires a non-empty export_id.")
        if not artifact_digest.strip():
            raise ValueError("Export approval requires a non-empty artifact_digest.")
        self.validate_revision_for_action(expected_revision)
        object.__setattr__(self, "revision", self.revision + 1)
        self._emit_event(
            ExportApproved,
            correlation_id=correlation_id,
            export_id=export_id,
            artifact_digest=artifact_digest,
            approver=actor.actor_id,
        )
        self._append_audit_event(AuditEvent(
            id=audit_id, action="approve_export", actor=actor.actor_id,
            component_versions=versions,
            policy_result=f"export_approved_{export_id}_{artifact_digest}",
            correlation_id=correlation_id,
        ))

    def attach_evidence(self, ev: Evidence, expected_revision: int, actor_id: str,
                        versions: VersionBundle, correlation_id: str, audit_id: str) -> QuarantineOutcome:
        """Attaches an Evidence item. Quarantined evidence is recorded but returns QuarantineOutcome."""
        self.validate_revision_for_action(expected_revision)
        
        if any(e.id == ev.id for e in self._evidence):
            raise InvalidFactOperationError(f"Evidence with ID '{ev.id}' already exists")
        
        if ev.parser_state == EvidenceParserState.QUARANTINED:
            self._append_evidence(ev)
            object.__setattr__(self, 'revision', self.revision + 1)
            
            self._emit_event(EvidenceQuarantined,
                correlation_id=correlation_id, timestamp=datetime.now(timezone.utc),
                evidence_id=ev.id, reason=f"parser_state={ev.parser_state.value}"
            )
            
            self._append_audit_event(
                AuditEvent(
                    id=audit_id, action="attach_evidence_quarantined", actor=actor_id,
                    component_versions=versions,
                    policy_result=f"evidence_quarantined_{ev.id}",
                    correlation_id=correlation_id
                )
            )
            
            return QuarantineOutcome(
                evidence_id=ev.id,
                recorded=True,
                reason=f"Evidence quarantined: parser_state={ev.parser_state.value}",
                case_revision=self.revision
            )
        
        self._append_evidence(ev)
        object.__setattr__(self, 'revision', self.revision + 1)
        
        self._emit_event(EvidenceAttached,
            correlation_id=correlation_id, timestamp=datetime.now(timezone.utc),
            evidence_id=ev.id, integrity_hash=ev.integrity_hash,
            origin=ev.origin, access_scope=ev.access_scope
        )
        
        self._append_audit_event(
            AuditEvent(
                id=audit_id, action="attach_evidence", actor=actor_id,
                component_versions=versions, policy_result=f"evidence_attached_{ev.id}",
                correlation_id=correlation_id
            )
        )
        
        return QuarantineOutcome(
            evidence_id=ev.id,
            recorded=True,
            reason="Evidence attached successfully",
            case_revision=self.revision
        )
