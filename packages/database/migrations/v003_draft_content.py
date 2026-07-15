"""Migration v003 — add draft_type, title, content columns to drafts table.

The domain Draft entity was extended with three content-carrying fields:
  - draft_type: the kind of document (legal_notice, rti, complaint, etc.)
  - title:      human-readable title for display in the UI
  - content:    the full AI-generated document text

SQLite does not support adding columns with constraints inside ALTER TABLE
ADD COLUMN, so we use TEXT NOT NULL DEFAULT '' for all three, which is safe
for existing rows.
"""

import sqlite3
from packages.database.migrations.base import Migration

V003_SQL = """
ALTER TABLE drafts ADD COLUMN draft_type TEXT NOT NULL DEFAULT '';
ALTER TABLE drafts ADD COLUMN title TEXT NOT NULL DEFAULT '';
ALTER TABLE drafts ADD COLUMN content TEXT NOT NULL DEFAULT '';
"""


class MigrationV003(Migration):
    version = 3
    name = "v003_draft_content_fields"
    sql = V003_SQL

    def apply(self, conn: sqlite3.Connection) -> None:
        for stmt in [s.strip() for s in V003_SQL.strip().split(';') if s.strip()]:
            conn.execute(stmt)
