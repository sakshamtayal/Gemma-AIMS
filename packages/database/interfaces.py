"""Persistence contracts for the NyayaBot database layer.

These protocols define the EXACT boundary between domain logic and storage.
They specify what the persistence layer MUST do, without dictating how.

DESIGN PRINCIPLES (from Claude's database architecture review, 2026-07-15):

1. CaseRepository is the PRIMARY repository.  Every Case mutation (record fact,
   confirm, attach evidence, transition state) commits atomically through
   CaseRepository.  Child repositories (Fact, Evidence, Draft, DelegationGrant,
   Timeline, TrustReport) exist ONLY as internal implementation details inside
   CaseRepository — they are NOT public protocols.

2. SessionRepository is a PEER of CaseRepository, not a child.  Sessions
   expire/revoke independently of Case data per DATABASE.md line 21.  Deleting a
   Case does NOT cascade-delete sessions.

3. CorpusRepository is STRUCTURALLY READ-ONLY at the connection level.
   The corpus SQLite connection opens with SQLITE_OPEN_READONLY per DATABASE.md.
   This prevents corpus poisoning through bug or injection.

4. EventRepository and AuditEventRepository are READ-ONLY.  Event writes are
   part of CaseRepository.commit() — the atomic transaction boundary spans state
   changes + event writes + audit writes.  No separate append() method exists
   because it would allow events to be written independently of Case mutations.

5. Child entities are NEVER mutated through their own repository.  Facts are
   confirmed through Case.confirm_fact(), evidence is attached through
   Case.attach_evidence(), drafts are managed through Case methods.  All
   mutations go through the aggregate root.
"""

from typing import Protocol, Optional, List
from packages.domain import (
    # Aggregate root
    Case,
    # Child entities (returned by Case, never persisted independently)
    Fact,
    Evidence,
    Draft,
    TimelineEvent,
    TrustReport,
    # Event types (stored independently for replay/audit)
    CaseEvent,
    AuditEvent,
    # Peer entity (sessions are independent of Case lifecycle)
    Session,
)


# ── PRIMARY AGGREGATE REPOSITORY ──────────────────────────────────────────────

class CaseRepository(Protocol):
    """Primary repository for the Case aggregate root.

    Every mutation to Case state (record fact, confirm, attach evidence,
    transition state, register delegation, delete) MUST commit atomically
    through this repository.  Child entities are loaded as part of Case
    and saved as part of Case — they are never read or written independently.

    Transaction boundary: CaseRepository.commit() spans:
      1. Load Case (verify revision)
      2. Apply domain command (mutate in-memory aggregate)
      3. Write changed child entities (facts, evidence, etc.)
      4. Advance cases.revision
      5. Append redacted audit_events row
      6. Commit
    All 6 steps are inside a single SQLite transaction.
    """

    def get(self, case_id: str) -> Optional[Case]:
        """Load the complete Case aggregate from persistent storage.

        Returns None if the Case does not exist or has been tombstoned.
        """
        ...

    def save(self, case: Case, expected_revision: int,
             idempotency_key: str) -> Case:
        """Persist the Case aggregate atomically.

        Uses optimistic concurrency: the write succeeds only if the current
        revision in the database matches expected_revision.  On mismatch,
        raises RevisionConflictError from packages.domain.exceptions.

        The idempotency_key makes this operation retry-safe.  If a prior
        commit completed under the same key, this call returns the stored
        operation result without reapplying domain side effects.  A new
        key guarantees a new attempt; a matching key may be deduplicated.
        Required by DATABASE_IMPLEMENTATION_PLAN.md §Case Commit Contract.

        The Case has already been advanced by the validated domain command;
        on success, returns that durable Case revision.
        """
        ...

    def list_by_owner(self, owner_id: str) -> List[Case]:
        """Return all non-deleted Cases owned by the given citizen."""
        ...


# ── PEER REPOSITORIES ─────────────────────────────────────────────────────────

class SessionRepository(Protocol):
    """PEER of CaseRepository, not a child.

    Sessions expire/revoke independently of Case data per DATABASE.md line 21.
    Deleting a Case does NOT cascade-delete sessions — a session referencing
    a deleted Case should fail gracefully, not be deleted silently.

    Sessions reference Case IDs but do NOT have a foreign-key dependency
    that cascades on Case deletion.
    """

    def create(self, session: Session) -> None:
        """Create a new session record."""
        ...

    def get(self, session_id: str) -> Optional[Session]:
        """Retrieve a session by its ID."""
        ...

    def list_by_case(self, case_id: str) -> List[Session]:
        """List all sessions that reference the given Case ID."""
        ...

    def delete(self, session_id: str) -> None:
        """Remove a session record (expiry/revocation)."""
        ...


class CorpusRepository(Protocol):
    """STRUCTURALLY READ-ONLY access to the legal corpus.

    The underlying SQLite connection MUST be opened with SQLITE_OPEN_READONLY
    per DATABASE.md.  This prevents corpus poisoning through bug or injection.
    No write path exists — enforced at the connection level, not by convention.

    The corpus contains constitutional provisions, statutes (BNS, BNSS, BSA),
    judgments, and legal templates.  It is content-addressed and signed.
    """

    def section_exists(self, statute_id: str) -> bool:
        """Check whether a statute section is present in the corpus."""
        ...

    def get_section_text(self, statute_id: str) -> Optional[str]:
        """Retrieve the full text of a statute section."""
        ...


# ── READ-ONLY EVENT STORES ────────────────────────────────────────────────────

class EventRepository(Protocol):
    """Read-only access to persisted domain events.

    Domain events are written atomically inside CaseRepository.save() as part
    of the Case mutation transaction.  This repository exposes them for
    queries, replay, and trust report generation — it does NOT accept writes.
    """

    def list_by_case(self, case_id: str) -> List[CaseEvent]:
        """Return REDACTED domain events for external consumption.

        Equivalent to case.domain_events — PII fields like Fact values
        and Provenance.source_id are replaced with [REDACTED].

        Raw (unredacted) events are an internal persistence and recovery
        capability — they are NOT part of the public protocol.
        """
        ...


class AuditEventRepository(Protocol):
    """Read-only access to persisted audit events.

    Audit events are written atomically inside CaseRepository.save() as part
    of the Case mutation transaction.  The audit table is STRUCTURALLY
    APPEND-ONLY — no UPDATE or DELETE path exists, even for the application.

    Audit events may outlive the Case they reference.  Deleting a Case
    does NOT delete its audit trail.
    """

    def list_by_case(self, case_id: str) -> List[AuditEvent]:
        """Return all audit events for the given Case, ordered by timestamp."""
        ...
