"""NyayaBot Database Layer — Persistence contracts for the Case aggregate.

Public protocols (5):
  - CaseRepository            primary aggregate repository
  - SessionRepository         peer (not child) of Case — independent lifecycle
  - CorpusRepository          structurally read-only legal corpus
  - EventRepository           read-only domain event store (redacted only)
  - AuditEventRepository      read-only, structurally append-only audit trail

Child repositories (Fact, Evidence, Draft, DelegationGrant, Timeline,
TrustReport) are NOT part of the public API.  They exist only as internal
implementation details inside CaseRepository.

Raw (unredacted) event access is an internal persistence capability only.
The public EventRepository returns redacted events exclusively.
"""

from packages.database.interfaces import (
    CaseRepository,
    SessionRepository,
    CorpusRepository,
    EventRepository,
    AuditEventRepository,
)
from packages.database.exceptions import (
    DatabaseException,
    DatabaseConnectionError,
    QueryError,
    TransactionError,
    MigrationError,
)
from packages.database.transaction import UnitOfWork, TransactionState

__all__ = [
    "CaseRepository",
    "SessionRepository",
    "CorpusRepository",
    "EventRepository",
    "AuditEventRepository",
    "UnitOfWork",
    "TransactionState",
    "DatabaseException",
    "DatabaseConnectionError",
    "QueryError",
    "TransactionError",
    "MigrationError",
]
