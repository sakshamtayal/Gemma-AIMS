"""Migration v002 — add sessions table (peer of Case, independent lifecycle).

Required by Task 6 (Repository Implementations) for SessionRepository
persistence.  The sessions table holds time-bounded authenticated
interaction contexts with consent grants.
"""

import sqlite3
from packages.database.migrations.base import Migration

V002_SQL = """
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    actor TEXT NOT NULL,
    case_scope TEXT NOT NULL,
    consent TEXT NOT NULL CHECK (json_valid(consent)),
    expiry TEXT NOT NULL,
    anti_replay_state TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_case ON sessions(case_scope);
"""


class MigrationV002(Migration):
    version = 2
    name = "v002_sessions"
    sql = V002_SQL

    def apply(self, conn: sqlite3.Connection) -> None:
        for stmt in _split_v002():
            conn.execute(stmt)


def _split_v002():
    """Split V002_SQL into individual statements for transactional safety."""
    return [s.strip() for s in V002_SQL.split(';') if s.strip()]
