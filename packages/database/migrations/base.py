"""Abstract base class for forward-only schema migrations."""

from abc import ABC, abstractmethod
import hashlib
import sqlite3


class Migration(ABC):
    """A single forward-only schema migration.

    Subclasses must define:
      - version: int    — strictly increasing, no gaps, no duplicates
      - name: str       — human-readable label for logging and error messages
      - sql: str        — the exact SQL this migration executes (for checksums)
      - apply(conn: sqlite3.Connection) -> None  — executes the migration SQL

    The `checksum` property computes SHA-256(sql) for tamper detection.
    The runner verifies this against stored checksums on every migrate() call.
    """

    version: int
    name: str
    sql: str

    @property
    def checksum(self) -> str:
        """SHA-256 hex digest of self.sql.  Immutable per migration version."""
        return hashlib.sha256(self.sql.encode("utf-8")).hexdigest()

    @abstractmethod
    def apply(self, conn: sqlite3.Connection) -> None:
        """Apply this migration to the given connection.

        The migration is executed inside a single SQLite transaction managed
        by the runner.  Do NOT call conn.commit() or conn.rollback() here —
        the runner handles transaction boundaries, version advancement, and
        schema_migrations logging atomically.
        """
        ...
