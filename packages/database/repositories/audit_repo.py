"""SQLite-backed AuditEventRepository — read-only audit trail.

Implements the AuditEventRepository protocol.  Audit events are written
atomically inside CaseRepository.save() as part of the Case mutation
transaction.  The audit table is STRUCTURALLY APPEND-ONLY — no UPDATE
or DELETE path exists.
"""

import sqlite3
from datetime import datetime
from typing import List

from packages.domain import AuditEvent, VersionBundle
from packages.database.serializers import deserialize_version_bundle


class SQLiteAuditEventRepository:
    """Read-only access to persisted audit events.

    Audit events are written atomically inside CaseRepository.save().
    The audit table is structurally append-only — no UPDATE or DELETE
    path exists, even for the application.

    Audit events may outlive the Case they reference.
    """

    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn
        self._conn.row_factory = sqlite3.Row

    def list_by_case(self, case_id: str) -> List[AuditEvent]:
        """Return all audit events for the given Case, ordered by timestamp."""
        rows = self._conn.execute(
            "SELECT * FROM audit_events WHERE case_id = ? ORDER BY timestamp",
            (case_id,),
        ).fetchall()

        return [
            AuditEvent(
                id=row["id"],
                action=row["action"],
                actor=row["actor"],
                component_versions=deserialize_version_bundle(row["component_versions"]),
                policy_result=row["policy_result"],
                correlation_id=row["correlation_id"],
                timestamp=datetime.fromisoformat(row["timestamp"]),
            )
            for row in rows
        ]
