"""SQLite-backed CaseRepository — the primary aggregate repository.

Implements the CaseRepository protocol with optimistic concurrency,
idempotency key tracking, and full aggregate round-trip serialization.
"""

import json
import sqlite3
from datetime import datetime, timezone
from typing import List, Optional

from packages.domain import (
    Case, Fact, Evidence, Draft, TimelineEvent, TrustReport,
    UserGoal, LegalIssue, ApplicableLaw, Citation, Strategy,
    AuditEvent, CaseEvent, Session,
    QuarantineOutcome,
    Provenance, ProvenanceSourceType,
    ConsentGrant, AuthorityAnchor, VersionBundle, DelegationGrant,
    FactStatus, EvidenceParserState, DateCertainty,
    UserGoalStatus, LegalIssueStatus, VerificationState,
    ApprovalState, CitationVerificationResult,
    Sensitivity, AccessScope, RetentionState, Jurisdiction,
    Actor, ActorRole, RiskLevel,
    CaseState,
    CaseCreated, StateTransitioned, FactRecorded, FactConfirmed,
    FactCorrected, FactContested, FactDeleted,
    EvidenceAttached, EvidenceQuarantined,
    CaseDeleted, ExportApproved,
    ConsentRevoked, AuthorityRetrieved, VerificationFailed, DraftApproved,
    EVENT_SCHEMA_VERSION,
    RevisionConflictError,
)
from packages.database.exceptions import QueryError, TransactionError
from packages.database.transaction import _ACTIVE_UOWS, TransactionState
from packages.database.serializers import (
    serialize_frozen_mapping,
    deserialize_frozen_mapping,
    serialize_provenance,
    deserialize_provenance,
    serialize_consent_grant,
    serialize_authority_anchor,
    serialize_version_bundle,
    deserialize_version_bundle,
    serialize_delegation_grant,
)


# ── Event type dispatch map for deserialization ───────────────────────────────

_EVENT_TYPE_MAP = {
    "CaseCreated": CaseCreated,
    "StateTransitioned": StateTransitioned,
    "FactRecorded": FactRecorded,
    "FactConfirmed": FactConfirmed,
    "FactCorrected": FactCorrected,
    "FactContested": FactContested,
    "FactDeleted": FactDeleted,
    "EvidenceAttached": EvidenceAttached,
    "EvidenceQuarantined": EvidenceQuarantined,
    "CaseDeleted": CaseDeleted,
    "ExportApproved": ExportApproved,
    "ConsentRevoked": ConsentRevoked,
    "AuthorityRetrieved": AuthorityRetrieved,
    "VerificationFailed": VerificationFailed,
    "DraftApproved": DraftApproved,
}


def _deserialize_event(row: sqlite3.Row) -> CaseEvent:
    """Reconstruct a CaseEvent from a case_events row."""
    payload = json.loads(row["payload"])
    event_type = row["event_type"]
    cls = _EVENT_TYPE_MAP.get(event_type)
    if cls is None:
        raise QueryError(f"Unknown event type '{event_type}' in case_events row {row['event_id']}")
    # Base fields common to all CaseEvents
    kwargs = {
        "event_id": row["event_id"],
        "case_id": row["case_id"],
        "revision": row["revision"],
        "correlation_id": row["correlation_id"],
        "timestamp": datetime.fromisoformat(row["timestamp"]),
        "schema_version": row["schema_version"],
    }
    # Type-specific fields from payload
    type_fields = {
        "CaseCreated": ["owner_id", "jurisdiction", "language", "retention_state"],
        "StateTransitioned": ["old_state", "new_state"],
        "FactRecorded": ["fact_id", "value", "sensitivity", "provenance"],
        "FactConfirmed": ["fact_id", "provenance"],
        "FactCorrected": ["old_fact_id", "new_fact_id", "value", "provenance"],
        "FactContested": ["fact_id", "provenance"],
        "FactDeleted": ["fact_id"],
        "EvidenceAttached": ["evidence_id", "integrity_hash", "origin", "access_scope"],
        "EvidenceQuarantined": ["evidence_id", "reason"],
        "CaseDeleted": ["reason"],
        "ExportApproved": ["export_id", "artifact_digest", "approver"],
    }
    for field_name in type_fields.get(event_type, []):
        if field_name in payload:
            val = payload[field_name]
            if field_name == "provenance":
                val = deserialize_provenance(json.dumps(val))
            elif field_name == "old_fact_id":
                kwargs["old_fact_id"] = val
                continue
            kwargs[field_name] = val
    return cls(**kwargs)


# ── Repository implementation ─────────────────────────────────────────────────

class SQLiteCaseRepository:
    """SQLite-backed Case aggregate repository.

    Implements the CaseRepository protocol.  All mutations are atomic
    within a caller-owned UnitOfWork.  The repository never manages its
    own transaction boundaries — it checks that a UnitOfWork is active
    on the connection before performing writes.

    Child entities (facts, evidence, drafts, etc.) are loaded as part
    of get() and saved as part of save() via a full-replacement strategy.
    """

    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn
        self._conn.row_factory = sqlite3.Row

    # ── Read ──────────────────────────────────────────────────────────────

    def get(self, case_id: str) -> Optional[Case]:
        """Load the complete Case aggregate from persistent storage.

        Returns None if the Case does not exist or has been tombstoned.
        """
        row = self._conn.execute(
            "SELECT * FROM cases WHERE id = ? AND is_deleted = 0",
            (case_id,),
        ).fetchone()
        if row is None:
            return None

        # Build Case with public fields
        case = Case(
            id=row["id"],
            owner=row["owner"],
            jurisdiction=Jurisdiction(row["jurisdiction"]),
            language=row["language"],
            retention_state=RetentionState(row["retention_state"]),
            state=CaseState(row["state"]),
            revision=row["revision"],
        )
        # Suppress auto-generated CaseCreated event (we're loading, not creating)
        object.__setattr__(case, '_domain_events', ())
        object.__setattr__(case, '_deleted', bool(row["is_deleted"]))

        # Load children into the frozen Case via object.__setattr__
        object.__setattr__(case, '_goals', tuple(self._load_user_goals(case_id)))
        object.__setattr__(case, '_facts', tuple(self._load_facts(case_id)))
        object.__setattr__(case, '_evidence', tuple(self._load_evidence(case_id)))
        object.__setattr__(case, '_drafts', tuple(self._load_drafts(case_id)))
        object.__setattr__(case, '_delegation_grants', tuple(self._load_delegation_grants(case_id)))
        object.__setattr__(case, '_timeline', tuple(self._load_timeline_events(case_id)))
        object.__setattr__(case, '_trust_reports', tuple(self._load_trust_reports(case_id)))
        object.__setattr__(case, '_issues', tuple(self._load_legal_issues(case_id)))
        object.__setattr__(case, '_strategies', tuple(self._load_strategies(case_id)))
        object.__setattr__(case, '_audit_trail', tuple(self._load_audit_events(case_id)))
        object.__setattr__(case, '_domain_events', tuple(self._load_case_events(case_id)))

        return case

    def list_by_owner(self, owner_id: str) -> List[Case]:
        """Return all non-deleted Cases owned by the given citizen."""
        rows = self._conn.execute(
            "SELECT id FROM cases WHERE owner = ? AND is_deleted = 0",
            (owner_id,),
        ).fetchall()
        return [self.get(row["id"]) for row in rows]

    # ── Write ─────────────────────────────────────────────────────────────

    def save(self, case: Case, expected_revision: int,
             idempotency_key: str) -> Case:
        """Persist the Case aggregate atomically.

        Blocker 5: Does NOT manage its own transaction.  The caller owns the
        UnitOfWork.  We verify that our connection is inside an active UoW.

        Blocker 6: Uses the operations table for idempotency tracking.
        """
        self._assert_active_uow()

        # ── Idempotency check (Blocker 6) ─────────────────────────────────
        existing_op = self._conn.execute(
            "SELECT status, result_revision FROM operations "
            "WHERE case_id = ? AND idempotency_key = ?",
            (case.id, idempotency_key),
        ).fetchone()

        if existing_op is not None:
            if existing_op["status"] == "completed":
                # Return the Case at the stored result_revision
                return self.get(case.id)
            elif existing_op["status"] == "failed":
                raise QueryError(
                    f"Idempotency key '{idempotency_key}' for case '{case.id}' "
                    f"was previously attempted and failed."
                )
            # 'pending' → proceed (retry in-flight operation)

        try:
            # ── Detect new vs existing (Blocker 1) ────────────────────────
            exists = self._conn.execute(
                "SELECT EXISTS(SELECT 1 FROM cases WHERE id = ? AND is_deleted = 0)",
                (case.id,),
            ).fetchone()[0]

            if not exists:
                self._insert_case(case)
            else:
                self._update_case(case, expected_revision)

            # ── Record operation AFTER case row exists ────────────────────
            now = datetime.now(timezone.utc).isoformat()
            if existing_op is None:
                self._conn.execute(
                    "INSERT INTO operations (case_id, idempotency_key, command_type, "
                    "request_digest, status, result_revision, created_at, updated_at) "
                    "VALUES (?, ?, 'save', ?, 'completed', ?, ?, ?)",
                    (case.id, idempotency_key, idempotency_key,
                     case.revision, now, now),
                )
            else:
                # Retry of pending operation — update to completed
                self._conn.execute(
                    "UPDATE operations SET status = 'completed', "
                    "result_revision = ?, updated_at = ? "
                    "WHERE case_id = ? AND idempotency_key = ?",
                    (case.revision, now, case.id, idempotency_key),
                )
        except Exception:
            # Mark as failed (Blocker 6)
            now = datetime.now(timezone.utc).isoformat()
            try:
                if existing_op is not None:
                    self._conn.execute(
                        "UPDATE operations SET status = 'failed', updated_at = ? "
                        "WHERE case_id = ? AND idempotency_key = ?",
                        (now, case.id, idempotency_key),
                    )
            except Exception:
                pass  # best-effort; original exception takes precedence
            raise

        return case

    # ── Internal: write helpers ───────────────────────────────────────────

    def _insert_case(self, case: Case) -> None:
        """INSERT a new case row + all children.  No CAS bump needed."""
        now = datetime.now(timezone.utc).isoformat()
        self._conn.execute(
            "INSERT INTO cases (id, owner, jurisdiction, language, "
            "retention_state, state, revision, created_at, updated_at, is_deleted) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (case.id, case.owner, case.jurisdiction.value, case.language,
             case.retention_state.value, case.state.value, case.revision,
             now, now, int(case._deleted)),
        )
        self._save_children(case)

    def _update_case(self, case: Case, expected_revision: int) -> None:
        """CAS bump an existing case row + replace all children."""
        from packages.database.concurrency import _bump_case_revision
        # CAS bump — raises RevisionConflictError on mismatch
        _bump_case_revision(self._conn, case.id, expected_revision)

        # Update the mutable fields
        self._conn.execute(
            "UPDATE cases SET state = ?, retention_state = ?, language = ?, "
            "is_deleted = ?, updated_at = datetime('now') "
            "WHERE id = ?",
            (case.state.value, case.retention_state.value, case.language,
             int(case._deleted), case.id),
        )
        self._save_children(case)

    def _save_children(self, case: Case) -> None:
        """Replace all child tables for the given case.

        Blocker 2: All aggregate fields are persisted (goals, legal issues
        with applicable laws and citations, strategies with strategy citations).
        """
        self._replace_children("user_goals", case.id,
                               self._insert_user_goal_rows, case.goals)
        self._replace_children("facts", case.id,
                               self._insert_fact_rows, case.facts)
        self._replace_children("evidence", case.id,
                               self._insert_evidence_rows, case.evidence)
        self._replace_children("drafts", case.id,
                               self._insert_draft_rows, case.drafts)
        self._replace_children("delegation_grants", case.id,
                               self._insert_delegation_grant_rows, case.delegation_grants)
        self._replace_children("timeline_events", case.id,
                               self._insert_timeline_rows, case.timeline)
        self._replace_children("trust_reports", case.id,
                               self._insert_trust_report_rows, case.trust_reports)
        # Append-only: audit_events and case_events are never deleted.
        # Only INSERT new events (INSERT OR IGNORE skips duplicates by PK).
        for audit in case.audit_trail:
            self._insert_audit_rows(case.id, audit)
        # Domain events (case_events) — append-only
        for event in case.raw_domain_events:
            self._insert_event_rows(case.id, event)
        self._replace_legal_issues(case.id, case.issues)
        # Strategies (with strategy_citations) — AFTER legal_issues
        self._replace_strategies(case.id, case.strategies)

        # Fact corrections (from corrected facts)
        self._save_fact_corrections(case.id, case.facts, case.raw_domain_events)

    def _replace_children(self, table: str, case_id: str,
                          insert_fn, children: list) -> None:
        """DELETE all rows in table for case_id, then re-INSERT from children."""
        self._conn.execute(f"DELETE FROM {table} WHERE case_id = ?", (case_id,))
        for child in children:
            insert_fn(case_id, child)

    def _replace_legal_issues(self, case_id: str, issues: list) -> None:
        """Replace legal_issues, applicable_laws, and citations.

        Also clears strategy_citations since they reference citations.
        Strategies are re-saved afterwards by _replace_strategies.
        """
        # Delete strategy_citations first (FK to citations)
        self._conn.execute(
            "DELETE FROM strategy_citations WHERE case_id = ?", (case_id,))
        # Delete citations (FK to applicable_laws)
        self._conn.execute(
            "DELETE FROM citations WHERE case_id = ?", (case_id,))
        self._conn.execute(
            "DELETE FROM applicable_laws WHERE case_id = ?", (case_id,))
        self._conn.execute(
            "DELETE FROM legal_issues WHERE case_id = ?", (case_id,))

        for issue in issues:
            self._conn.execute(
                "INSERT INTO legal_issues (id, case_id, jurisdiction, timeframe, "
                "status, alternative_classifications) VALUES (?, ?, ?, ?, ?, ?)",
                (issue.id, case_id, issue.jurisdiction.value, issue.timeframe,
                 issue.status.value,
                 json.dumps(list(issue.alternative_classifications))),
            )
            for law in issue.considered_laws:
                eff_end = law.effective_period_end.isoformat() if law.effective_period_end else None
                self._conn.execute(
                    "INSERT INTO applicable_laws (id, case_id, legal_issue_id, "
                    "authority_version, effective_period_start, effective_period_end, "
                    "applicability_rationale) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (law.id, case_id, issue.id, law.authority_version,
                     law.effective_period_start.isoformat(), eff_end,
                     law.applicability_rationale),
                )
                for citation in law.citations:
                    self._conn.execute(
                        "INSERT INTO citations (id, case_id, applicable_law_id, "
                        "anchor_source_collection, anchor_version_id, anchor_section, "
                        "anchor_paragraph, anchor_page, verification_result) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (citation.id, case_id, law.id,
                         citation.anchor.source_collection,
                         citation.anchor.version_id,
                         citation.anchor.section,
                         citation.anchor.paragraph,
                         citation.anchor.page,
                         citation.verification_result.value),
                    )

    def _replace_strategies(self, case_id: str, strategies: list) -> None:
        """Replace strategies and strategy_citations.

        Strategy citations are also inserted into the citations table
        (with applicable_law_id=NULL) so that strategy_citations can FK to them.
        """
        self._conn.execute(
            "DELETE FROM strategy_citations WHERE case_id = ?", (case_id,))
        self._conn.execute(
            "DELETE FROM strategies WHERE case_id = ?", (case_id,))

        for strat in strategies:
            self._conn.execute(
                "INSERT INTO strategies (id, case_id, assumptions, dependencies, "
                "action_risk) VALUES (?, ?, ?, ?, ?)",
                (strat.id, case_id,
                 json.dumps(list(strat.assumptions)),
                 json.dumps(list(strat.dependencies)),
                 strat.action_risk.value),
            )
            for citation in strat.citations:
                # Insert citation into citations table first (FK requirement)
                self._conn.execute(
                    "INSERT INTO citations (id, case_id, applicable_law_id, "
                    "anchor_source_collection, anchor_version_id, anchor_section, "
                    "anchor_paragraph, anchor_page, verification_result) "
                    "VALUES (?, ?, NULL, ?, ?, ?, ?, ?, ?)",
                    (citation.id, case_id,
                     citation.anchor.source_collection,
                     citation.anchor.version_id,
                     citation.anchor.section,
                     citation.anchor.paragraph,
                     citation.anchor.page,
                     citation.verification_result.value),
                )
                self._conn.execute(
                    "INSERT INTO strategy_citations (case_id, strategy_id, citation_id) "
                    "VALUES (?, ?, ?)",
                    (case_id, strat.id, citation.id),
                )

    # ── Internal: child row inserters ──────────────────────────────────────

    def _insert_user_goal_rows(self, case_id: str, goal: UserGoal) -> None:
        self._conn.execute(
            "INSERT INTO user_goals (id, case_id, source_text, language, "
            "intent, status) VALUES (?, ?, ?, ?, ?, ?)",
            (goal.id, case_id, goal.source_text, goal.language,
             goal.intent, goal.status.value),
        )

    def _insert_fact_rows(self, case_id: str, fact: Fact) -> None:
        self._conn.execute(
            "INSERT INTO facts (id, case_id, value, sensitivity, provenance, "
            "status, confidence, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (fact.id, case_id, fact.value, fact.sensitivity.value,
             serialize_provenance(fact.provenance), fact.status.value,
             fact.confidence, datetime.now(timezone.utc).isoformat()),
        )

    def _insert_evidence_rows(self, case_id: str, ev: Evidence) -> None:
        self._conn.execute(
            "INSERT INTO evidence (id, case_id, integrity_hash, origin, "
            "access_scope, parser_state, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (ev.id, case_id, ev.integrity_hash, ev.origin,
             ev.access_scope.value, ev.parser_state.value,
             datetime.now(timezone.utc).isoformat()),
        )

    def _insert_draft_rows(self, case_id: str, draft: Draft) -> None:
        fact_bindings = serialize_frozen_mapping(draft.fact_bindings)
        self._conn.execute(
            "INSERT INTO drafts (id, case_id, template_version, "
            "verification_state, approval_state, fact_bindings, placeholders, "
            "draft_type, title, content, "
            "created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (draft.id, case_id, draft.template_version,
             draft.verification_state.value, draft.approval_state.value,
             fact_bindings, json.dumps(list(draft.placeholders)),
             draft.draft_type, draft.title, draft.content,
             datetime.now(timezone.utc).isoformat()),
        )

    def _insert_delegation_grant_rows(self, case_id: str, grant: DelegationGrant) -> None:
        expires = grant.expires_at.isoformat() if grant.expires_at else None
        self._conn.execute(
            "INSERT INTO delegation_grants (grant_id, case_id, delegatee_id, "
            "delegated_by_owner, scope, granted_at, expires_at, revoked) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (grant.grant_id, case_id, grant.delegatee_id,
             grant.delegated_by_owner, grant.scope,
             grant.granted_at.isoformat(), expires, int(grant.revoked)),
        )

    def _insert_timeline_rows(self, case_id: str, ev: TimelineEvent) -> None:
        computation = serialize_frozen_mapping(ev.computation_inputs)
        self._conn.execute(
            "INSERT INTO timeline_events (id, case_id, source, date_certainty, "
            "timezone, event_date, computation_inputs) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (ev.id, case_id, ev.source, ev.date_certainty.value,
             ev.timezone, ev.event_date.isoformat(), computation),
        )

    def _insert_trust_report_rows(self, case_id: str, report: TrustReport) -> None:
        self._conn.execute(
            "INSERT INTO trust_reports (id, case_id, coverage, freshness, "
            "fact_completeness, privacy, risk, limitations) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (report.id, case_id, report.coverage,
             report.freshness.isoformat(), report.fact_completeness,
             report.privacy, report.risk.value,
             json.dumps(list(report.limitations))),
        )

    def _insert_audit_rows(self, case_id: str, event: AuditEvent) -> None:
        self._conn.execute(
            "INSERT OR IGNORE INTO audit_events (id, case_id, action, actor, "
            "component_versions, policy_result, correlation_id, timestamp) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (event.id, case_id, event.action, event.actor,
             serialize_version_bundle(event.component_versions),
             event.policy_result, event.correlation_id,
             event.timestamp.isoformat()),
        )

    def _insert_event_rows(self, case_id: str, event: CaseEvent) -> None:
        import hashlib
        payload = json.dumps(_event_to_payload(event), default=str, ensure_ascii=False)
        payload_digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        self._conn.execute(
            "INSERT OR IGNORE INTO case_events (event_id, case_id, revision, correlation_id, "
            "timestamp, schema_version, event_type, payload, payload_digest) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (event.event_id, case_id, event.revision, event.correlation_id,
             event.timestamp.isoformat(), event.schema_version,
             type(event).__name__, payload, payload_digest),
        )

    def _save_fact_corrections(self, case_id: str, facts: list,
                                 domain_events: list) -> None:
        """Persist correction lineage from FactCorrected domain events.

        The frozen domain records corrections via FactCorrected(old_fact_id,
        new_fact_id) events, not via Fact.superseded_by_id.  We extract
        (old_id → new_id) pairs from the event stream and insert into
        the fact_corrections table.
        """
        from packages.domain.events import FactCorrected
        for event in domain_events:
            if isinstance(event, FactCorrected):
                self._conn.execute(
                    "INSERT OR IGNORE INTO fact_corrections "
                    "(case_id, fact_id, corrected_fact_id, created_at) "
                    "VALUES (?, ?, ?, datetime('now'))",
                    (case_id, event.new_fact_id, event.old_fact_id),
                )

    # ── Internal: child loaders ────────────────────────────────────────────

    def _load_user_goals(self, case_id: str) -> list:
        rows = self._conn.execute(
            "SELECT * FROM user_goals WHERE case_id = ?", (case_id,)
        ).fetchall()
        return [
            UserGoal(
                id=row["id"], source_text=row["source_text"],
                language=row["language"], intent=row["intent"],
                status=UserGoalStatus(row["status"]),
            )
            for row in rows
        ]

    def _load_facts(self, case_id: str) -> list:
        rows = self._conn.execute(
            "SELECT * FROM facts WHERE case_id = ?", (case_id,)
        ).fetchall()
        return [
            Fact(
                id=row["id"], value=row["value"],
                sensitivity=Sensitivity(row["sensitivity"]),
                provenance=deserialize_provenance(row["provenance"]),
                status=FactStatus(row["status"]),
                confidence=row["confidence"],
            )
            for row in rows
        ]

    def _load_evidence(self, case_id: str) -> list:
        rows = self._conn.execute(
            "SELECT * FROM evidence WHERE case_id = ?", (case_id,)
        ).fetchall()
        return [
            Evidence(
                id=row["id"], integrity_hash=row["integrity_hash"],
                origin=row["origin"],
                access_scope=AccessScope(row["access_scope"]),
                parser_state=EvidenceParserState(row["parser_state"]),
            )
            for row in rows
        ]

    def _load_drafts(self, case_id: str) -> list:
        rows = self._conn.execute(
            "SELECT * FROM drafts WHERE case_id = ?", (case_id,)
        ).fetchall()
        results = []
        for row in rows:
            fact_bindings = deserialize_frozen_mapping(row["fact_bindings"])
            placeholders = tuple(json.loads(row["placeholders"]))
            # draft_type/title/content may be absent in rows written before v003
            row_keys = row.keys() if hasattr(row, 'keys') else dict(row).keys()
            results.append(Draft(
                id=row["id"], template_version=row["template_version"],
                verification_state=VerificationState(row["verification_state"]),
                approval_state=ApprovalState(row["approval_state"]),
                fact_bindings=fact_bindings,
                placeholders=placeholders,
                draft_type=row["draft_type"] if "draft_type" in row_keys else "",
                title=row["title"] if "title" in row_keys else "",
                content=row["content"] if "content" in row_keys else "",
            ))
        return results

    def _load_delegation_grants(self, case_id: str) -> list:
        rows = self._conn.execute(
            "SELECT * FROM delegation_grants WHERE case_id = ?", (case_id,)
        ).fetchall()
        return [
            DelegationGrant(
                grant_id=row["grant_id"], delegatee_id=row["delegatee_id"],
                delegated_by_owner=row["delegated_by_owner"],
                scope=row["scope"],
                granted_at=datetime.fromisoformat(row["granted_at"]),
                expires_at=datetime.fromisoformat(row["expires_at"]) if row["expires_at"] else None,
                revoked=bool(row["revoked"]),
            )
            for row in rows
        ]

    def _load_timeline_events(self, case_id: str) -> list:
        rows = self._conn.execute(
            "SELECT * FROM timeline_events WHERE case_id = ?", (case_id,)
        ).fetchall()
        results = []
        for row in rows:
            computation_inputs = deserialize_frozen_mapping(row["computation_inputs"])
            results.append(TimelineEvent(
                id=row["id"], source=row["source"],
                date_certainty=DateCertainty(row["date_certainty"]),
                timezone=row["timezone"],
                event_date=datetime.fromisoformat(row["event_date"]),
                computation_inputs=computation_inputs,
            ))
        return results

    def _load_trust_reports(self, case_id: str) -> list:
        rows = self._conn.execute(
            "SELECT * FROM trust_reports WHERE case_id = ?", (case_id,)
        ).fetchall()
        return [
            TrustReport(
                id=row["id"], coverage=row["coverage"],
                freshness=datetime.fromisoformat(row["freshness"]),
                fact_completeness=row["fact_completeness"],
                privacy=row["privacy"],
                risk=RiskLevel(row["risk"]),
                limitations=tuple(json.loads(row["limitations"])),
            )
            for row in rows
        ]

    def _load_legal_issues(self, case_id: str) -> list:
        """Load legal_issues with nested applicable_laws and citations (Blocker 2)."""
        issue_rows = self._conn.execute(
            "SELECT * FROM legal_issues WHERE case_id = ?", (case_id,)
        ).fetchall()

        issues = []
        for irow in issue_rows:
            law_rows = self._conn.execute(
                "SELECT * FROM applicable_laws WHERE case_id = ? AND legal_issue_id = ?",
                (case_id, irow["id"]),
            ).fetchall()

            laws = []
            for lrow in law_rows:
                citation_rows = self._conn.execute(
                    "SELECT * FROM citations WHERE case_id = ? AND applicable_law_id = ?",
                    (case_id, lrow["id"]),
                ).fetchall()

                citations = tuple(
                    Citation(
                        id=crow["id"],
                        anchor=AuthorityAnchor(
                            source_collection=crow["anchor_source_collection"],
                            version_id=crow["anchor_version_id"],
                            section=crow["anchor_section"],
                            paragraph=crow["anchor_paragraph"],
                            page=crow["anchor_page"],
                        ),
                        verification_result=CitationVerificationResult(crow["verification_result"]),
                    )
                    for crow in citation_rows
                )

                eff_end = datetime.fromisoformat(lrow["effective_period_end"]) if lrow["effective_period_end"] else None
                laws.append(ApplicableLaw(
                    id=lrow["id"],
                    authority_version=lrow["authority_version"],
                    effective_period_start=datetime.fromisoformat(lrow["effective_period_start"]),
                    effective_period_end=eff_end,
                    applicability_rationale=lrow["applicability_rationale"],
                    citations=citations,
                ))

            issues.append(LegalIssue(
                id=irow["id"],
                jurisdiction=Jurisdiction(irow["jurisdiction"]),
                timeframe=irow["timeframe"],
                status=LegalIssueStatus(irow["status"]),
                alternative_classifications=tuple(json.loads(irow["alternative_classifications"])),
                considered_laws=tuple(laws),
            ))

        return issues

    def _load_strategies(self, case_id: str) -> list:
        """Load strategies with strategy_citations (Blocker 2)."""
        strat_rows = self._conn.execute(
            "SELECT * FROM strategies WHERE case_id = ?", (case_id,)
        ).fetchall()

        strategies = []
        for srow in strat_rows:
            sc_rows = self._conn.execute(
                "SELECT sc.citation_id, c.anchor_source_collection, "
                "c.anchor_version_id, c.anchor_section, c.anchor_paragraph, "
                "c.anchor_page, c.verification_result "
                "FROM strategy_citations sc "
                "JOIN citations c ON sc.case_id = c.case_id AND sc.citation_id = c.id "
                "WHERE sc.case_id = ? AND sc.strategy_id = ?",
                (case_id, srow["id"]),
            ).fetchall()

            citations = tuple(
                Citation(
                    id=crow["citation_id"],
                    anchor=AuthorityAnchor(
                        source_collection=crow["anchor_source_collection"],
                        version_id=crow["anchor_version_id"],
                        section=crow["anchor_section"],
                        paragraph=crow["anchor_paragraph"],
                        page=crow["anchor_page"],
                    ),
                    verification_result=CitationVerificationResult(crow["verification_result"]),
                )
                for crow in sc_rows
            )

            strategies.append(Strategy(
                id=srow["id"],
                assumptions=tuple(json.loads(srow["assumptions"])),
                dependencies=tuple(json.loads(srow["dependencies"])),
                action_risk=RiskLevel(srow["action_risk"]),
                citations=citations,
            ))

        return strategies

    def _load_audit_events(self, case_id: str) -> list:
        rows = self._conn.execute(
            "SELECT * FROM audit_events WHERE case_id = ? ORDER BY timestamp",
            (case_id,),
        ).fetchall()
        return [
            AuditEvent(
                id=row["id"], action=row["action"], actor=row["actor"],
                component_versions=deserialize_version_bundle(row["component_versions"]),
                policy_result=row["policy_result"],
                correlation_id=row["correlation_id"],
                timestamp=datetime.fromisoformat(row["timestamp"]),
            )
            for row in rows
        ]

    def _load_case_events(self, case_id: str) -> list:
        rows = self._conn.execute(
            "SELECT * FROM case_events WHERE case_id = ? ORDER BY revision, event_id",
            (case_id,),
        ).fetchall()
        return [_deserialize_event(row) for row in rows]

    # ── UnitOfWork guard (Blocker 5) ───────────────────────────────────────

    def _assert_active_uow(self) -> None:
        """Verify that this repository's connection is inside an active UnitOfWork.

        The caller owns the transaction — the repository never manages its own.
        """
        conn_id = id(self._conn)
        active = _ACTIVE_UOWS.get(conn_id)
        if active is None or not active.is_active:
            raise TransactionError(
                "SQLiteCaseRepository.save() requires an active UnitOfWork "
                "on its connection.  Wrap save() calls in a UnitOfWork context "
                "manager owned by the caller."
            )


# ── Helpers ───────────────────────────────────────────────────────────────────

def _event_to_payload(event: CaseEvent) -> dict:
    """Extract type-specific fields from a CaseEvent for JSON serialization."""
    import dataclasses
    fields = {}
    for f in dataclasses.fields(event):
        name = f.name
        # Skip base fields that go into case_events columns directly
        if name in ("event_id", "case_id", "revision", "correlation_id",
                     "timestamp", "schema_version"):
            continue
        val = getattr(event, name)
        if isinstance(val, datetime):
            val = val.isoformat()
        elif isinstance(val, Provenance):
            val = json.loads(serialize_provenance(val))
        elif hasattr(val, 'value'):
            val = val.value
        elif isinstance(val, tuple):
            val = list(val)
        fields[name] = val
    return fields
