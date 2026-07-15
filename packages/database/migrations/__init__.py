"""Migration registry and forward-only runner.

Architecture (from Task 3 specification, revised after rejection):
  - PRAGMA user_version is the canonical migration state.
  - Each migration runs inside an EXPLICIT SQLite transaction
    (BEGIN IMMEDIATE ... COMMIT) that also covers the PRAGMA user_version
    advance and schema_migrations log insert.  A mid-migration failure
    rolls back the entire batch.
  - Checksum verification: stored checksums are compared against
    registered migration checksums on every migrate() call.  Mismatches
    raise MigrationError (tamper detection).
  - Forward-only: versions below or equal to the current version are skipped.
  - Missing or duplicate version numbers raise MigrationError.
  - If PRAGMA user_version exceeds the highest registered version, raise MigrationError.
"""

import sqlite3
from typing import List, Dict
from packages.database.exceptions import MigrationError
from packages.database.migrations.base import Migration
from packages.database.migrations.v001_initial import MigrationV001
from packages.database.migrations.v002_sessions import MigrationV002
from packages.database.migrations.v003_draft_content import MigrationV003


# ── Registry ──────────────────────────────────────────────────────────────────

MIGRATIONS: List[Migration] = [
    MigrationV001(),
    MigrationV002(),
    MigrationV003(),
]


def _build_registry() -> Dict[int, Migration]:
    """Return {version: Migration} dict with validation."""
    seen: Dict[int, Migration] = {}
    max_seen = 0
    for m in MIGRATIONS:
        v = m.version
        if not isinstance(v, int) or v < 1:
            raise MigrationError(
                f"Migration '{m.name}' has invalid version {v!r}."
            )
        if v != max_seen + 1:
            if v in seen:
                raise MigrationError(
                    f"Duplicate migration version {v}: "
                    f"'{seen[v].name}' and '{m.name}'."
                )
            raise MigrationError(
                f"Migration version gap: expected {max_seen + 1}, got {v} ('{m.name}')."
            )
        seen[v] = m
        max_seen = v
    return seen


def _current_version(conn: sqlite3.Connection) -> int:
    return conn.execute("PRAGMA user_version").fetchone()[0]


def _set_version(conn: sqlite3.Connection, version: int) -> None:
    conn.execute(f"PRAGMA user_version = {version}")


def _table_exists(conn: sqlite3.Connection, table_name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,)
    ).fetchone()
    return row is not None


def _get_stored_checksum(conn: sqlite3.Connection, version: int) -> str | None:
    """Return the checksum stored in schema_migrations for the given version."""
    row = conn.execute(
        "SELECT checksum FROM schema_migrations WHERE version = ?",
        (version,)
    ).fetchone()
    return row[0] if row else None


# ── Runner ────────────────────────────────────────────────────────────────────

def migrate(conn: sqlite3.Connection) -> List[Migration]:
    """Run all pending forward-only migrations on the given connection.

    Steps:
      1. Build and validate the migration registry.
      2. Read PRAGMA user_version.
      3. Verify stored checksums for already-applied migrations.
      4. For each pending migration (version > db_version):
         a. BEGIN IMMEDIATE transaction.
         b. migration.apply(conn) — executes SQL statements.
         c. Set PRAGMA user_version to the migration version.
         d. INSERT into schema_migrations with checksum.
         e. COMMIT.
         On any failure, ROLLBACK and raise MigrationError.

    Returns:
      List of Migration objects that were applied (may be empty).
    """
    registry = _build_registry()
    max_version = max(registry.keys())
    db_version = _current_version(conn)

    if db_version > max_version:
        raise MigrationError(
            f"Database version ({db_version}) exceeds highest registered "
            f"migration ({max_version}). Downgrading is not supported."
        )

    # ── Verify checksums for already-applied migrations ───────────────────
    if db_version > 0:
        if not _table_exists(conn, "schema_migrations"):
            raise MigrationError(
                f"Database is at version {db_version} but schema_migrations "
                f"table does not exist. Inconsistent state."
            )
        for version in range(1, db_version + 1):
            stored = _get_stored_checksum(conn, version)
            if stored is None:
                raise MigrationError(
                    f"Migration version {version} is within PRAGMA user_version "
                    f"({db_version}) but has no entry in schema_migrations."
                )
            registered = registry[version].checksum
            if stored != registered:
                raise MigrationError(
                    f"Checksum mismatch for migration v{version} ('{registry[version].name}'): "
                    f"stored={stored[:16]}..., registered={registered[:16]}..."
                )

    # ── Defensive: db_version == 0 but tables exist ───────────────────────
    if db_version == 0:
        if _table_exists(conn, "schema_migrations"):
            raise MigrationError(
                "schema_migrations table exists but PRAGMA user_version is 0. "
                "Database was migrated by an external tool."
            )
        if _table_exists(conn, "cases"):
            raise MigrationError(
                "Migration target tables exist but PRAGMA user_version is 0. "
                "Inconsistent state — restore from backup or reset."
            )

    # ── Apply pending migrations ──────────────────────────────────────────
    applied: List[Migration] = []

    for version in sorted(registry.keys()):
        if version <= db_version:
            continue

        migration = registry[version]

        try:
            conn.execute("BEGIN IMMEDIATE")
            migration.apply(conn)
            _set_version(conn, version)
            conn.execute(
                "INSERT INTO schema_migrations (version, checksum, applied_at) "
                "VALUES (?, ?, datetime('now'))",
                (version, migration.checksum)
            )
            conn.commit()
            applied.append(migration)
        except MigrationError:
            conn.rollback()
            raise
        except Exception:
            conn.rollback()
            raise MigrationError(
                f"Migration '{migration.name}' (version {version}) failed "
                f"and was rolled back."
            ) from None

    return applied
