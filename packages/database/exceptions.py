"""Persistence-layer exceptions.

These are distinct from packages.domain.exceptions — they represent database
failures (connection, query, transaction, migration), not domain rule violations.
"""


class DatabaseException(Exception):
    """Base exception for all persistence-layer errors."""
    pass


class DatabaseConnectionError(DatabaseException):
    """Failed to open, authenticate, or maintain a database connection.
    
    Raised on: SQLCipher key mismatch, SQLite file lock contention,
    missing database file, or corrupted WAL/journal.
    """
    pass


class QueryError(DatabaseException):
    """A database query failed at execution time.
    
    Raised on: constraint violations, type mismatches, schema drift,
    or stale references (e.g., querying a deleted Case that was
    tombstoned after the query was prepared).
    """
    pass


class TransactionError(DatabaseException):
    """A transaction could not be committed or was explicitly aborted.
    
    Raised on: commit failures due to disk full, WAL checkpoint errors,
    or explicit rollback after a domain-level error inside a Unit of Work.
    """
    pass


class MigrationError(DatabaseException):
    """Schema migration failed or was applied out of order.
    
    Raised on: missing migration file, version mismatch, failed DDL
    statement, or attempt to run a migration that has already been applied
    at a higher version.
    """
    pass
