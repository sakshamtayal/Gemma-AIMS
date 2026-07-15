"""SQLite-backed CorpusRepository — read-only legal corpus access.

Implements the CorpusRepository protocol.  The underlying SQLite connection
is expected to be opened with SQLITE_OPEN_READONLY — this repository provides
only query methods with no write path.

For NyayaBot, the corpus contains constitutional provisions, statutes
(BNS, BNSS, BSA), judgments, and legal templates.
"""

import sqlite3
from typing import Optional


class SQLiteCorpusRepository:
    """Structurally read-only access to the legal corpus.

    No write path exists — enforced at the connection level by the caller
    opening the connection with SQLITE_OPEN_READONLY.
    """

    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn
        self._conn.row_factory = sqlite3.Row

    def section_exists(self, statute_id: str) -> bool:
        """Check whether a statute section is present in the corpus."""
        row = self._conn.execute(
            "SELECT 1 FROM corpus WHERE id = ?", (statute_id,)
        ).fetchone()
        return row is not None

    def get_section_text(self, statute_id: str) -> Optional[str]:
        """Retrieve the full text of a statute section."""
        row = self._conn.execute(
            "SELECT text FROM corpus WHERE id = ?", (statute_id,)
        ).fetchone()
        if row is None:
            return None
        return row["text"]
