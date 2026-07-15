"""Migration v001 — initial schema.

Applies the full approved Task 2 schema from packages.database.schema.
Each SQL statement is executed individually via conn.execute() inside
the runner's explicit BEGIN IMMEDIATE ... COMMIT transaction.

We avoid conn.executescript() because it auto-commits pending transactions
and does not roll back on mid-script errors.
"""

import sqlite3
from packages.database.migrations.base import Migration
from packages.database.schema import SCHEMA_SQL


class MigrationV001(Migration):
    version = 1
    name = "v001_initial_schema"
    sql = SCHEMA_SQL

    def apply(self, conn: sqlite3.Connection) -> None:
        """Execute each SQL statement inside the runner's transaction."""
        for statement in _split_statements(SCHEMA_SQL):
            if statement:
                conn.execute(statement)


def _split_statements(sql: str) -> list[str]:
    """Split SQL using SQLite's parser-aware statement boundary detector.

    A lexical ``str.split(';')`` corrupts trigger bodies because their
    ``BEGIN ... END`` block contains internal semicolons.  ``complete_statement``
    understands SQLite quoting and trigger grammar, while leaving transaction
    ownership with the migration runner.
    """
    statements: list[str] = []
    pending = ""
    for line in sql.splitlines(keepends=True):
        pending += line
        if sqlite3.complete_statement(pending):
            statement = pending.strip()
            if statement:
                statements.append(statement)
            pending = ""
    if pending.strip():
        raise ValueError("Migration SQL ends with an incomplete statement.")
    return statements
