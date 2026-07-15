"""SQLite-backed EventRepository — read-only domain event store.

Implements the EventRepository protocol.  Returns REDACTED events for
external consumption — PII fields like Fact values and Provenance.source_id
are replaced with [REDACTED].

Raw (unredacted) event access is an internal persistence capability only
and is NOT part of the public protocol.
"""

import json
import sqlite3
from datetime import datetime
from typing import List

from packages.domain import CaseEvent, Provenance
from packages.domain.events import (
    CaseCreated, StateTransitioned, FactRecorded, FactConfirmed,
    FactCorrected, FactContested, FactDeleted,
    EvidenceAttached, EvidenceQuarantined,
    CaseDeleted, ExportApproved, ConsentRevoked,
    AuthorityRetrieved, VerificationFailed, DraftApproved,
)
from packages.database.serializers import deserialize_provenance
from packages.database.exceptions import QueryError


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


class SQLiteEventRepository:
    """Read-only access to persisted domain events.

    Domain events are written atomically inside CaseRepository.save().
    This repository exposes only REDACTED events for external consumption.
    """

    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn
        self._conn.row_factory = sqlite3.Row

    def list_by_case(self, case_id: str) -> List[CaseEvent]:
        """Return REDACTED domain events for external consumption.

        PII fields like Fact values and Provenance.source_id are replaced
        with [REDACTED].
        """
        rows = self._conn.execute(
            "SELECT * FROM case_events WHERE case_id = ? ORDER BY revision, event_id",
            (case_id,),
        ).fetchall()

        events = []
        for row in rows:
            event = self._deserialize_event(row)
            events.append(event.redact())
        return events

    def _deserialize_event(self, row: sqlite3.Row) -> CaseEvent:
        """Reconstruct a CaseEvent from a case_events row."""
        payload = json.loads(row["payload"])
        event_type = row["event_type"]
        cls = _EVENT_TYPE_MAP.get(event_type)
        if cls is None:
            raise QueryError(
                f"Unknown event type '{event_type}' in case_events "
                f"row {row['event_id']}"
            )

        kwargs = {
            "event_id": row["event_id"],
            "case_id": row["case_id"],
            "revision": row["revision"],
            "correlation_id": row["correlation_id"],
            "timestamp": datetime.fromisoformat(row["timestamp"]),
            "schema_version": row["schema_version"],
        }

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
            "ConsentRevoked": ["session_id", "purpose"],
            "AuthorityRetrieved": ["issue_id", "law_id", "citation_id"],
            "VerificationFailed": ["target_id", "finding_id", "failures"],
            "DraftApproved": ["draft_id", "approver"],
        }

        for field_name in type_fields.get(event_type, []):
            if field_name in payload:
                val = payload[field_name]
                if field_name == "provenance":
                    val = deserialize_provenance(json.dumps(val))
                elif field_name == "failures":
                    val = tuple(val)
                kwargs[field_name] = val

        return cls(**kwargs)
