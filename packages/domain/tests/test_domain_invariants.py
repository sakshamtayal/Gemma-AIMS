import unittest
import dataclasses
from datetime import datetime, timedelta, timezone
from packages.domain.exceptions import (
    InvalidStateTransitionError,
    RevisionConflictError,
    InvalidFactOperationError,
    ConsentScopeViolation,
    EvidenceQuarantinedError,
    AuthorizationError
)
from packages.domain.value_objects import (
    Provenance, VersionBundle, ConsentGrant, AuthorityAnchor, RiskLevel,
    FactStatus, ProvenanceSourceType, EvidenceParserState, DateCertainty,
    Sensitivity, AccessScope, RetentionState, Jurisdiction, Actor, ActorRole,
    DelegationGrant, VerificationState, ApprovalState
)
from packages.domain.lifecycle import CaseState
from packages.domain.events import (
    CaseCreated, CaseDeleted, ExportApproved, FactRecorded, FactContested, FactDeleted,
    VerificationFailed,
)
from packages.domain.entities import (
    Case, Fact, Evidence, Session, UserGoal, AuditEvent, Citation, LegalIssue,
    TimelineEvent, QuarantineOutcome, Draft
)


class TestDomainInvariants(unittest.TestCase):

    def setUp(self):
        # Setup boilerplate versions and IDs for testing
        self.versions = VersionBundle(
            application="1.0.0",
            workflow="1.0.0",
            policy="1.0.0",
            model="gemma-2b-v1",
            corpus="primary-sources-2026",
            template="standard-review-v1",
            verifier="shield-verifier-v1"
        )
        self.prov_user = Provenance(
            source_type=ProvenanceSourceType.USER_ASSERTION,
            source_id="citizen-42",
            timestamp=datetime.now(timezone.utc)
        )
        self.prov_model = Provenance(
            source_type=ProvenanceSourceType.MODEL_PROPOSAL,
            source_id="gemma-model",
            timestamp=datetime.now(timezone.utc)
        )

    def test_case_creation_and_initial_invariants(self):
        """Verify Case aggregates are generated with consistent starting states and default lists."""
        case = Case(
            id="case-100",
            owner="user-alpha",
            jurisdiction=Jurisdiction.IN_DL,
            language="en",
            retention_state=RetentionState.STANDARD_3YR
        )

        self.assertEqual(case.state, CaseState.OPEN)
        self.assertEqual(case.revision, 1)
        self.assertEqual(len(case.facts), 0)
        self.assertEqual(len(case.audit_trail), 0)
        self.assertEqual(len(case.evidence), 0)

    def test_satisfies_valid_state_transitions(self):
        """Test standard procedural case progress transition flow matches sequence diagrams."""
        case = Case(
            id="case-200", owner="user-alpha", jurisdiction=Jurisdiction.IN_DL, language="en", retention_state=RetentionState.STANDARD_3YR
        )

        # Open -> Intake (revision starts at 1, expected_revision=1)
        case.transition_to(
            action_name="begin_intake",
            actor_id="user-alpha",
            next_state=CaseState.INTAKE,
            versions=self.versions,
            correlation_id="corr-1",
            audit_id="audit-1",
            expected_revision=1
        )
        self.assertEqual(case.state, CaseState.INTAKE)
        self.assertEqual(case.revision, 2)
        self.assertEqual(len(case.audit_trail), 1)

        # Intake -> Researching (revision is now 2, expected_revision=2)
        case.transition_to("start_research", "user-alpha", CaseState.RESEARCHING, self.versions, "corr-2", "audit-2", expected_revision=2)
        self.assertEqual(case.state, CaseState.RESEARCHING)

        # Researching -> Planning (revision is now 3, expected_revision=3)
        case.transition_to("start_planning", "user-alpha", CaseState.PLANNING, self.versions, "corr-3", "audit-3", expected_revision=3)
        self.assertEqual(case.state, CaseState.PLANNING)

        # Planning -> Drafting (revision is now 4, expected_revision=4)
        case.transition_to("drafting_content", "user-alpha", CaseState.DRAFTING, self.versions, "corr-4", "audit-4", expected_revision=4)
        self.assertEqual(case.state, CaseState.DRAFTING)

        # Drafting -> Review (revision is now 5, expected_revision=5)
        case.transition_to("submitting_review", "user-alpha", CaseState.REVIEW, self.versions, "corr-5", "audit-5", expected_revision=5)
        self.assertEqual(case.state, CaseState.REVIEW)

        # Review -> Closed (revision is now 6, expected_revision=6)
        case.transition_to("closing_case", "user-alpha", CaseState.CLOSED, self.versions, "corr-6", "audit-6", expected_revision=6)
        self.assertEqual(case.state, CaseState.CLOSED)

        # Closed -> Archived (revision is now 7, expected_revision=7)
        case.transition_to("archiving_case", "user-alpha", CaseState.ARCHIVED, self.versions, "corr-7", "audit-7", expected_revision=7)
        self.assertEqual(case.state, CaseState.ARCHIVED)

    def test_unsupported_scope_transitions_are_reprinted_deterministically(self):
        """Ensure skipping state machine slots or breaking constraints raises InvalidStateTransitionError."""
        case = Case(
            id="case-300", owner="user-alpha", jurisdiction=Jurisdiction.IN_DL, language="en", retention_state=RetentionState.STANDARD_3YR
        )
        
        # Open -> Drafting (Illegal skip) - revision is 1, expected_revision=1
        with self.assertRaises(InvalidStateTransitionError):
            case.transition_to("skip_flow", "user-alpha", CaseState.DRAFTING, self.versions, "corr-e", "audit-e", expected_revision=1)

        # Terminal state changes - revision starts at 1
        case.transition_to("begin_intake", "user-alpha", CaseState.INTAKE, self.versions, "corr", "audit", expected_revision=1)
        case.transition_to("escalate_intake", "user-alpha", CaseState.ESCALATED, self.versions, "corr", "audit", expected_revision=2)
        case.transition_to("submit_review", "user-alpha", CaseState.REVIEW, self.versions, "corr", "audit", expected_revision=3)
        case.transition_to("close_case", "user-alpha", CaseState.CLOSED, self.versions, "corr", "audit", expected_revision=4)
        case.transition_to("archive_case", "user-alpha", CaseState.ARCHIVED, self.versions, "corr", "audit", expected_revision=5)
        
        # Try shifting from terminal Archived - revision is now 6
        with self.assertRaises(InvalidStateTransitionError):
            case.transition_to("reopen_case", "user-alpha", CaseState.OPEN, self.versions, "corr", "audit", expected_revision=6)

    def test_optimistic_revision_protects_concurrent_writes(self):
        """Test expected_revision mismatch prevents collision update mutations."""
        case = Case(
            id="case-400", owner="user-alpha", jurisdiction=Jurisdiction.IN_DL, language="en", retention_state=RetentionState.STANDARD_3YR
        )
        
        fact_item = Fact(
            id="fact-1",
            value="Imminent eviction threat",
            sensitivity=Sensitivity.STANDARD,
            provenance=self.prov_user,
            status=FactStatus.PROPOSED,
            confidence=1.0
        )

        # Current revision is 1, but we send expected=2 (conflict!)
        with self.assertRaises(RevisionConflictError):
            case.record_fact(fact_item, expected_revision=2, actor_id="user-alpha", versions=self.versions, correlation_id="c", audit_id="a")

        # Valid revision 1 works
        case.record_fact(fact_item, expected_revision=1, actor_id="user-alpha", versions=self.versions, correlation_id="c", audit_id="a")
        self.assertEqual(case.revision, 2)

    def test_fact_confirmation_and_provenance_flow(self):
        """Validate Fact confirmation state transitions from proposed to confirmed and updates metadata."""
        case = Case(
            id="case-500", owner="user-alpha", jurisdiction=Jurisdiction.IN_DL, language="en", retention_state=RetentionState.STANDARD_3YR
        )
        
        proposed_fact = Fact(
            id="fact-proposed",
            value="Proposed tenancy began Dec 2024",
            sensitivity=Sensitivity.STANDARD,
            provenance=self.prov_model,
            status=FactStatus.PROPOSED,
            confidence=0.85
        )
        
        case.record_fact(proposed_fact, expected_revision=1, actor_id="model", versions=self.versions, correlation_id="corr-p", audit_id="au-p")
        self.assertEqual(case.facts[0].status, FactStatus.PROPOSED)
        
        # Confirming fact — F2: requires Actor with owner/delegate authorization
        owner_actor = Actor(actor_id="user-alpha", role=ActorRole.OWNER)
        case.confirm_fact("fact-proposed", expected_revision=2, actor=owner_actor, versions=self.versions, correlation_id="corr-c", audit_id="au-c")
        
        self.assertEqual(case.facts[0].status, FactStatus.CONFIRMED)
        self.assertEqual(case.facts[0].provenance.source_type, ProvenanceSourceType.USER_CONFIRMATION)
        self.assertEqual(case.facts[0].provenance.source_id, "user-alpha")

        # Re-confirming a confirmed fact raises an error
        with self.assertRaises(InvalidFactOperationError):
            case.confirm_fact("fact-proposed", expected_revision=3, actor=owner_actor, versions=self.versions, correlation_id="corr-err", audit_id="au-err")

    def test_fact_corrections_preserve_lineage(self):
        """Test correcting a fact. It deprecates/sets the old fact as corrected, and appends the new corrected fact."""
        case = Case(
            id="case-600", owner="user-alpha", jurisdiction=Jurisdiction.IN, language="en", retention_state=RetentionState.STANDARD_3YR
        )
        
        # First record a proposed fact, then confirm it
        old_fact = Fact(
            id="fact-old",
            value="Damaged occurs 10th Jan",
            sensitivity=Sensitivity.STANDARD,
            provenance=self.prov_user,
            status=FactStatus.PROPOSED,
            confidence=1.0
        )
        case.record_fact(old_fact, 1, "citizen", self.versions, "corr", "aud")
        owner_actor = Actor(actor_id="user-alpha", role=ActorRole.OWNER)
        case.confirm_fact("fact-old", 2, owner_actor, self.versions, "corr-conf", "aud-conf")
        
        corrected_fact = Fact(
            id="fact-new",
            value="Damage occurred 11th Jan, correction from landlord slip",
            sensitivity=Sensitivity.STANDARD,
            provenance=self.prov_user,
            status=FactStatus.PROPOSED,
            confidence=1.0
        )
        
        case.correct_fact(
            old_fact_id="fact-old",
            new_fact=corrected_fact,
            expected_revision=3,
            actor_id="citizen",
            versions=self.versions,
            correlation_id="corr-cor",
            audit_id="aud-cor"
        )
        
        # Old fact updated status
        self.assertEqual(case.facts[0].status, FactStatus.CORRECTED)
        # Lineage retained by preserving both facts in append-only structure
        self.assertEqual(len(case.facts), 2)
        self.assertEqual(case.facts[1].id, "fact-new")
        self.assertEqual(case.facts[1].value, "Damage occurred 11th Jan, correction from landlord slip")

    def test_attachments_and_evidence_quarantine_checks(self):
        """Verify adding evidence. Quarantined evidence returns QuarantineOutcome instead of raising."""
        case = Case(
            id="case-700", owner="user-alpha", jurisdiction=Jurisdiction.IN, language="en", retention_state=RetentionState.STANDARD_3YR
        )
        
        clean_evidence = Evidence(
            id="doc-clean",
            integrity_hash="abcde12345",
            origin="upload",
            access_scope=AccessScope.CASE_PRIVATE,
            parser_state=EvidenceParserState.PARSED
        )
        
        malicious_evidence = Evidence(
            id="doc-threat",
            integrity_hash="badhash_threat",
            origin="upload",
            access_scope=AccessScope.CASE_PRIVATE,
            parser_state=EvidenceParserState.QUARANTINED
        )

        # Quarantined document returns QuarantineOutcome instead of raising
        outcome = case.attach_evidence(malicious_evidence, 1, "user", self.versions, "corr", "aud")
        self.assertIsInstance(outcome, QuarantineOutcome)
        self.assertTrue(outcome.is_quarantined)
        self.assertEqual(outcome.evidence_id, "doc-threat")
        self.assertIn("quarantined", outcome.reason.lower())

        # Clean document is approved (revision is now 2 after quarantined recording)
        outcome2 = case.attach_evidence(clean_evidence, 2, "user", self.versions, "corr", "aud")
        self.assertIsInstance(outcome2, QuarantineOutcome)
        self.assertFalse(outcome2.is_quarantined)
        self.assertEqual(outcome2.evidence_id, "doc-clean")
        self.assertEqual(len(case.evidence), 2)  # quarantined IS recorded + clean

    def test_session_expiry_and_granular_consent_checks(self):
        """Assert session validations and ConsentGrants block accesses without appropriate consent scopes."""
        now = datetime.now(timezone.utc)
        
        # 1. Expired consent grant
        expired_grant = ConsentGrant(
            purpose="review",
            permitted_data_classes={"pii", "case_details"},
            destination="local_orchestrator",
            expiry=now - timedelta(hours=1)
        )
        expired_session = Session(
            id="sess-ex",
            actor="expert",
            case_scope="case-700",
            consent=expired_grant,
            expiry=now + timedelta(hours=1),
            anti_replay_state="state_token"
        )
        
        with self.assertRaises(ConsentScopeViolation):
            expired_session.check_valid_and_consent({"pii"})

        # 2. Revoked grant
        revoked_grant = ConsentGrant(
            purpose="review",
            permitted_data_classes={"pii"},
            destination="local_orchestrator",
            expiry=now + timedelta(hours=1),
            revoked=True
        )
        revoked_session = Session(
            id="sess-rv",
            actor="expert",
            case_scope="case-700",
            consent=revoked_grant,
            expiry=now + timedelta(hours=1),
            anti_replay_state="ok"
        )
        with self.assertRaises(ConsentScopeViolation):
            revoked_session.check_valid_and_consent({"pii"})

        # 3. Missing specific consent scope
        valid_grant = ConsentGrant(
            purpose="review",
            permitted_data_classes={"case_details"},  # does not contain "pii"
            destination="local_orchestrator",
            expiry=now + timedelta(hours=1)
        )
        valid_session = Session(
            id="sess-ok",
            actor="expert",
            case_scope="case-700",
            consent=valid_grant,
            expiry=now + timedelta(hours=1),
            anti_replay_state="ok"
        )
        
        # Check permissions for case_details (succeeds)
        valid_session.check_valid_and_consent({"case_details"})
        
        # Check permissions requiring "pii" as well (fails)
        with self.assertRaises(ConsentScopeViolation):
            valid_session.check_valid_and_consent({"case_details", "pii"})

    def test_f1_entities_are_externally_immutable(self):
        """F1: Fact/Evidence/Case entities cannot be mutated externally."""
        case = Case(
            id="case-f1", owner="user-alpha", jurisdiction=Jurisdiction.IN_DL,
            language="en", retention_state=RetentionState.STANDARD_3YR
        )
        # Case.id is frozen — assignment raises FrozenInstanceError
        with self.assertRaises(dataclasses.FrozenInstanceError):
            case.id = "tampered"
        with self.assertRaises(dataclasses.FrozenInstanceError):
            case.state = CaseState.CLOSED
        with self.assertRaises(dataclasses.FrozenInstanceError):
            case.revision = 999

        # Fact is frozen
        fact = Fact(
            id="f1", value="test", sensitivity=Sensitivity.STANDARD,
            provenance=self.prov_user, status=FactStatus.PROPOSED, confidence=0.5
        )
        with self.assertRaises(dataclasses.FrozenInstanceError):
            fact.status = FactStatus.CONFIRMED  # would bypass confirmation

    def test_f2_unauthorized_actor_cannot_confirm_facts(self):
        """F2/F1 (round 2): Only owner or delegated citizen WITH a registered
        DelegationGrant may confirm facts. Self-asserted delegated_by is gone."""
        case = Case(
            id="case-f2", owner="user-alpha", jurisdiction=Jurisdiction.IN_DL,
            language="en", retention_state=RetentionState.STANDARD_3YR
        )
        fact = Fact(
            id="f2", value="test", sensitivity=Sensitivity.STANDARD,
            provenance=self.prov_model, status=FactStatus.PROPOSED, confidence=0.5
        )
        case.record_fact(fact, 1, "model", self.versions, "corr", "aud")

        # Unauthorized actor (a random model) cannot confirm
        unauthorized = Actor(actor_id="attacker", role=ActorRole.MODEL)
        with self.assertRaises(AuthorizationError):
            case.confirm_fact("f2", 2, unauthorized, self.versions, "corr-x", "aud-x")

        # Self-asserted DELEGATED_CITIZEN WITHOUT a registered grant cannot confirm
        # (this is the attack GPT-5.6 demonstrated: Actor(delegated_by="owner"))
        fake_delegate = Actor(actor_id="attacker", role=ActorRole.DELEGATED_CITIZEN)
        with self.assertRaises(AuthorizationError):
            case.confirm_fact("f2", 2, fake_delegate, self.versions, "corr-x", "aud-x")

        # Authorized owner can confirm
        owner = Actor(actor_id="user-alpha", role=ActorRole.OWNER)
        case.confirm_fact("f2", 2, owner, self.versions, "corr-ok", "aud-ok")
        self.assertEqual(case.facts[0].status, FactStatus.CONFIRMED)

        # Now test the proper delegation flow on a fresh Case
        case2 = Case(
            id="case-f2b", owner="user-alpha", jurisdiction=Jurisdiction.IN_DL,
            language="en", retention_state=RetentionState.STANDARD_3YR
        )
        fact2 = Fact(
            id="f2b", value="test", sensitivity=Sensitivity.STANDARD,
            provenance=self.prov_model, status=FactStatus.PROPOSED, confidence=0.5
        )
        case2.record_fact(fact2, 1, "model", self.versions, "corr", "aud")

        # Owner registers a delegation grant for the spouse
        grant = DelegationGrant(
            grant_id="grant-1", delegatee_id="spouse",
            delegated_by_owner="user-alpha", scope="confirm_facts"
        )
        owner_actor = Actor(actor_id="user-alpha", role=ActorRole.OWNER)
        case2.register_delegation(grant, expected_revision=2, actor=owner_actor,
                                   versions=self.versions, correlation_id="corr-g", audit_id="aud-g")

        # Now the spouse (with registered grant) CAN confirm
        spouse = Actor(actor_id="spouse", role=ActorRole.DELEGATED_CITIZEN)
        case2.confirm_fact("f2b", 3, spouse, self.versions, "corr-d", "aud-d")
        self.assertEqual(case2.facts[0].status, FactStatus.CONFIRMED)

        # Stranger claiming DELEGATED_CITIZEN without a matching grant cannot confirm
        case3 = Case(
            id="case-f2c", owner="user-alpha", jurisdiction=Jurisdiction.IN_DL,
            language="en", retention_state=RetentionState.STANDARD_3YR
        )
        fact3 = Fact(
            id="f2c", value="test", sensitivity=Sensitivity.STANDARD,
            provenance=self.prov_model, status=FactStatus.PROPOSED, confidence=0.5
        )
        case3.record_fact(fact3, 1, "model", self.versions, "corr", "aud")
        stranger = Actor(actor_id="stranger", role=ActorRole.DELEGATED_CITIZEN)
        with self.assertRaises(AuthorizationError):
            case3.confirm_fact("f2c", 2, stranger, self.versions, "corr-x", "aud-x")

        # Revoking a grant blocks future confirmations by that delegatee
        case4 = Case(
            id="case-f2d", owner="user-alpha", jurisdiction=Jurisdiction.IN_DL,
            language="en", retention_state=RetentionState.STANDARD_3YR
        )
        fact4 = Fact(
            id="f2d", value="test", sensitivity=Sensitivity.STANDARD,
            provenance=self.prov_model, status=FactStatus.PROPOSED, confidence=0.5
        )
        case4.record_fact(fact4, 1, "model", self.versions, "corr", "aud")
        grant2 = DelegationGrant(
            grant_id="grant-2", delegatee_id="friend",
            delegated_by_owner="user-alpha", scope="confirm_facts"
        )
        case4.register_delegation(grant2, 2, owner_actor, self.versions, "corr-g", "aud-g")
        # Revoke
        case4.revoke_delegation("grant-2", 3, owner_actor, self.versions, "corr-r", "aud-r")
        # Friend can no longer confirm
        friend = Actor(actor_id="friend", role=ActorRole.DELEGATED_CITIZEN)
        with self.assertRaises(AuthorizationError):
            case4.confirm_fact("f2d", 4, friend, self.versions, "corr-x", "aud-x")

    def test_f3_events_are_redacted_on_external_access(self):
        """F3: domain_events property returns redacted copies; raw events stay internal.
        F3 (round 2): Provenance.source_id is also redacted on external view."""
        case = Case(
            id="case-f3", owner="user-alpha", jurisdiction=Jurisdiction.IN_DL,
            language="en", retention_state=RetentionState.STANDARD_3YR
        )
        fact = Fact(
            id="f3", value="Tenant paid ₹50,000 to Rajesh Kumar at 123 Main St",
            sensitivity=Sensitivity.STANDARD,
            provenance=self.prov_model, status=FactStatus.PROPOSED, confidence=0.9
        )
        case.record_fact(fact, 1, "model", self.versions, "corr", "aud")

        # External view: value AND provenance.source_id are redacted
        external_events = case.domain_events
        fact_recorded = [e for e in external_events if isinstance(e, FactRecorded)][0]
        self.assertEqual(fact_recorded.value, "[REDACTED]")
        self.assertEqual(fact_recorded.provenance.source_id, "[REDACTED]")

        # Internal view: raw value AND source_id preserved
        raw_events = case.raw_domain_events
        raw_fact_recorded = [e for e in raw_events if isinstance(e, FactRecorded)][0]
        self.assertIn("Rajesh Kumar", raw_fact_recorded.value)
        self.assertEqual(raw_fact_recorded.provenance.source_id, "gemma-model")

    def test_f3_fact_confirmed_provenance_redacted(self):
        """F3 (round 2): FactConfirmed.redact() redacts Provenance.source_id."""
        from packages.domain.events import FactConfirmed
        case = Case(
            id="case-f3b", owner="user-alpha", jurisdiction=Jurisdiction.IN_DL,
            language="en", retention_state=RetentionState.STANDARD_3YR
        )
        fact = Fact(
            id="f3b", value="test", sensitivity=Sensitivity.STANDARD,
            provenance=self.prov_model, status=FactStatus.PROPOSED, confidence=0.9
        )
        case.record_fact(fact, 1, "model", self.versions, "corr", "aud")
        owner = Actor(actor_id="user-alpha", role=ActorRole.OWNER)
        case.confirm_fact("f3b", 2, owner, self.versions, "corr-c", "aud-c")

        external = case.domain_events
        confirmed = [e for e in external if isinstance(e, FactConfirmed)][0]
        self.assertEqual(confirmed.provenance.source_id, "[REDACTED]")

        raw = case.raw_domain_events
        raw_confirmed = [e for e in raw if isinstance(e, FactConfirmed)][0]
        self.assertEqual(raw_confirmed.provenance.source_id, "user-alpha")

    def test_f2_round2_dict_fields_are_deeply_immutable(self):
        """Nested mutable values cannot bypass entity immutability."""
        draft = Draft(
            id="d1", template_version="v1",
            verification_state=VerificationState.PENDING,
            approval_state=ApprovalState.DRAFT,
            fact_bindings={"name": "before", "nested": {"name": "before"}}
        )
        # Mutating the mapping raises TypeError
        with self.assertRaises(TypeError):
            draft.fact_bindings["name"] = "after"
        with self.assertRaises(TypeError):
            draft.fact_bindings["nested"]["name"] = "after"

        ev = TimelineEvent(
            id="t1", source="court", date_certainty=DateCertainty.CERTAIN,
            timezone="Asia/Kolkata", event_date=datetime.now(timezone.utc),
            computation_inputs={"key": "val", "nested": {"key": "val"}}
        )
        with self.assertRaises(TypeError):
            ev.computation_inputs["key"] = "tampered"
        with self.assertRaises(TypeError):
            ev.computation_inputs["nested"]["key"] = "tampered"

    def test_fact_unknown_contested_and_deleted_paths(self):
        """The documented Fact lifecycle retains unknown, contested, and deleted states."""
        case = Case(
            id="case-fact-lifecycle", owner="user-alpha", jurisdiction=Jurisdiction.IN,
            language="en", retention_state=RetentionState.STANDARD_3YR,
        )
        unknown = Fact(
            id="unknown-date", value="Date of eviction is unknown",
            sensitivity=Sensitivity.STANDARD, provenance=self.prov_user,
            status=FactStatus.UNKNOWN, confidence=0.0,
        )
        case.record_fact(unknown, 1, "user-alpha", self.versions, "c1", "a1")
        self.assertEqual(case.facts[0].status, FactStatus.UNKNOWN)

        owner = Actor(actor_id="user-alpha", role=ActorRole.OWNER)
        case.contest_fact("unknown-date", 2, owner, self.versions, "c2", "a2")
        self.assertEqual(case.facts[0].status, FactStatus.CONTESTED)
        self.assertTrue(any(isinstance(event, FactContested) for event in case.raw_domain_events))

        case.delete_fact("unknown-date", 3, owner, self.versions, "c3", "a3")
        self.assertEqual(case.facts[0].status, FactStatus.DELETED)
        self.assertTrue(any(isinstance(event, FactDeleted) for event in case.raw_domain_events))

    def test_timeline_accepts_any_valid_iana_timezone(self):
        """Timezone validation supports NRIs without hardcoding a regional allowlist."""
        TimelineEvent(
            id="t-london", source="citizen", date_certainty=DateCertainty.CERTAIN,
            timezone="Europe/London", event_date=datetime.now(timezone.utc),
        )
        with self.assertRaises(ValueError):
            TimelineEvent(
                id="t-invalid", source="citizen", date_certainty=DateCertainty.CERTAIN,
                timezone="Not/A_Timezone", event_date=datetime.now(timezone.utc),
            )

    def test_case_does_not_own_session_records(self):
        """Sessions are security-context records, not Case aggregate state."""
        case = Case(
            id="case-no-session", owner="user-alpha", jurisdiction=Jurisdiction.IN,
            language="en", retention_state=RetentionState.STANDARD_3YR,
        )
        self.assertFalse(hasattr(case, "sessions"))

    def test_case_deletion_is_owner_authorized_and_terminal(self):
        """Deletion writes a tombstone and blocks further aggregate mutation."""
        case = Case(
            id="case-delete", owner="user-alpha", jurisdiction=Jurisdiction.IN,
            language="en", retention_state=RetentionState.STANDARD_3YR,
        )
        owner = Actor(actor_id="user-alpha", role=ActorRole.OWNER)
        case.delete_case("citizen requested erasure", 1, owner, self.versions, "c1", "a1")
        self.assertTrue(case.is_deleted)
        self.assertTrue(any(isinstance(event, CaseDeleted) for event in case.raw_domain_events))
        redacted = [event for event in case.domain_events if isinstance(event, CaseDeleted)][0]
        self.assertEqual(redacted.reason, "[REDACTED]")
        with self.assertRaises(InvalidFactOperationError):
            case.transition_to("begin", "user-alpha", CaseState.INTAKE, self.versions, "c2", "a2", 2)

    def test_export_approval_is_owner_authorized_and_digest_bound(self):
        """An export is released only after owner approval of its exact bytes."""
        case = Case(
            id="case-export", owner="user-alpha", jurisdiction=Jurisdiction.IN,
            language="en", retention_state=RetentionState.STANDARD_3YR,
        )
        attacker = Actor(actor_id="attacker", role=ActorRole.MODEL)
        with self.assertRaises(AuthorizationError):
            case.approve_export(
                "export-1", "sha256:abc", 1, attacker, self.versions, "c1", "a1",
            )

        owner = Actor(actor_id="user-alpha", role=ActorRole.OWNER)
        case.approve_export(
            "export-1", "sha256:abc", 1, owner, self.versions, "c2", "a2",
        )
        self.assertEqual(case.revision, 2)
        raw = [event for event in case.raw_domain_events if isinstance(event, ExportApproved)]
        self.assertEqual(len(raw), 1)
        self.assertEqual(raw[0].artifact_digest, "sha256:abc")
        external = [event for event in case.domain_events if isinstance(event, ExportApproved)][0]
        self.assertEqual(external.approver, "[REDACTED]")

    def test_verification_failures_are_normalized_to_an_immutable_tuple(self):
        """Frozen events must not retain caller-owned mutable failure lists."""
        failures = ["citation missing"]
        event = VerificationFailed(
            event_id="event-verification", case_id="case-verification", revision=1,
            correlation_id="corr", timestamp=datetime.now(timezone.utc),
            schema_version="1.0.0", target_id="draft-1", finding_id="finding-1",
            failures=failures,
        )
        failures.append("late mutation")
        self.assertEqual(event.failures, ("citation missing",))
        self.assertIsInstance(event.failures, tuple)
        with self.assertRaises(TypeError):
            VerificationFailed(
                event_id="bad-event", case_id="case-verification", revision=1,
                correlation_id="corr", timestamp=datetime.now(timezone.utc),
                schema_version="1.0.0", target_id="draft-1", finding_id="finding-1",
                failures=(123,),
            )

    def test_f7_case_created_emitted_on_construction(self):
        """F7: Case construction emits a CaseCreated event."""
        case = Case(
            id="case-f7", owner="user-alpha", jurisdiction=Jurisdiction.IN_DL,
            language="hi", retention_state=RetentionState.STANDARD_3YR
        )
        events = case.raw_domain_events
        self.assertEqual(len(events), 1)
        self.assertIsInstance(events[0], CaseCreated)
        self.assertEqual(events[0].owner_id, "user-alpha")
        self.assertEqual(events[0].jurisdiction, "IN-DL")
        self.assertEqual(events[0].language, "hi")

    def test_f7_planning_can_skip_to_review(self):
        """F7: PLANNING -> REVIEW is a valid transition (skip drafting)."""
        case = Case(
            id="case-f7b", owner="user-alpha", jurisdiction=Jurisdiction.IN_DL,
            language="en", retention_state=RetentionState.STANDARD_3YR
        )
        case.transition_to("begin_intake", "user", CaseState.INTAKE, self.versions, "c1", "a1", 1)
        case.transition_to("research", "user", CaseState.RESEARCHING, self.versions, "c2", "a2", 2)
        case.transition_to("plan", "user", CaseState.PLANNING, self.versions, "c3", "a3", 3)
        # Skip drafting — go directly to review
        case.transition_to("skip_draft", "user", CaseState.REVIEW, self.versions, "c4", "a4", 4)
        self.assertEqual(case.state, CaseState.REVIEW)

    def test_f5_consent_grant_normalizes_mutable_set(self):
        """F5: ConsentGrant accepts a mutable set and normalizes to FrozenSet."""
        now = datetime.now(timezone.utc)
        grant = ConsentGrant(
            purpose="review",
            permitted_data_classes={"pii", "case_details"},  # mutable set
            destination="local",
            expiry=now + timedelta(hours=1)
        )
        self.assertIsInstance(grant.permitted_data_classes, frozenset)
        self.assertEqual(grant.permitted_data_classes, frozenset({"pii", "case_details"}))

    def test_f5_fact_confidence_validated(self):
        """F5: Fact.confidence must be in [0.0, 1.0]."""
        with self.assertRaises(ValueError):
            Fact(
                id="bad", value="x", sensitivity=Sensitivity.STANDARD,
                provenance=self.prov_user, status=FactStatus.PROPOSED, confidence=1.5
            )
        with self.assertRaises(ValueError):
            Fact(
                id="bad", value="x", sensitivity=Sensitivity.STANDARD,
                provenance=self.prov_user, status=FactStatus.PROPOSED, confidence=-0.1
            )


if __name__ == "__main__":
    unittest.main()
