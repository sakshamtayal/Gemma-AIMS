"""SQLite-backed SessionRepository — peer repository for Case-independent sessions.

Implements the SessionRepository protocol.  Sessions expire/revoke independently
of Case data.  Deleting a Case does NOT cascade-delete sessions.
"""

import json
import sqlite3
from datetime import datetime, timezone
from typing import List, Optional

from packages.domain import Session, ConsentGrant
from packages.database.serializers import serialize_consent_grant, deserialize_consent_grant


class SQLiteSessionRepository:
    """SQLite-backed Session repository.

    Sessions are peers of Cases, not children.  A session referencing a
    deleted Case should fail gracefully, not be deleted silently.
    """

    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn

    def create(self, session: Session) -> None:
        """Create a new session record."""
        consent_json = serialize_consent_grant(session.consent)
        self._conn.execute(
            "INSERT INTO sessions (id, actor, case_scope, consent, expiry, "
            "anti_replay_state) VALUES (?, ?, ?, ?, ?, ?)",
            (session.id, session.actor, session.case_scope,
             consent_json, session.expiry.isoformat(),
             session.anti_replay_state),
        )

    def get(self, session_id: str) -> Optional[Session]:
        """Retrieve a session by its ID."""
        row = self._conn.execute(
            "SELECT * FROM sessions WHERE id = ?", (session_id,)
        ).fetchone()
        if row is None:
            return None
        return Session(
            id=row["id"],
            actor=row["actor"],
            case_scope=row["case_scope"],
            consent=deserialize_consent_grant(row["consent"]),
            expiry=datetime.fromisoformat(row["expiry"]),
            anti_replay_state=row["anti_replay_state"],
        )

    def list_by_case(self, case_id: str) -> List[Session]:
        """List all sessions that reference the given Case ID."""
        rows = self._conn.execute(
            "SELECT * FROM sessions WHERE case_scope = ?", (case_id,)
        ).fetchall()
        return [
            Session(
                id=row["id"],
                actor=row["actor"],
                case_scope=row["case_scope"],
                consent=deserialize_consent_grant(row["consent"]),
                expiry=datetime.fromisoformat(row["expiry"]),
                anti_replay_state=row["anti_replay_state"],
            )
            for row in rows
        ]

    def delete(self, session_id: str) -> None:
        """Remove a session record (expiry/revocation)."""
        self._conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
