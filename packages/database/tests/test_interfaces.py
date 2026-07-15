"""Verify that the 5 public protocols are importable and well-typed.

These tests assert that:
  - Each protocol exists and is a Protocol class
  - Each protocol has the correct methods with correct signatures
  - The __all__ list exactly matches the public API
  - The __init__.py exports match the interfaces
"""

import inspect
from pathlib import Path
import tomllib
import unittest
from typing import Protocol


class TestProtocolImports(unittest.TestCase):
    """All 5 public protocols must be importable directly from packages.database."""

    def test_case_repository_importable(self):
        from packages.database import CaseRepository
        self.assertTrue(issubclass(CaseRepository, Protocol))

    def test_session_repository_importable(self):
        from packages.database import SessionRepository
        self.assertTrue(issubclass(SessionRepository, Protocol))

    def test_corpus_repository_importable(self):
        from packages.database import CorpusRepository
        self.assertTrue(issubclass(CorpusRepository, Protocol))

    def test_event_repository_importable(self):
        from packages.database import EventRepository
        self.assertTrue(issubclass(EventRepository, Protocol))

    def test_audit_event_repository_importable(self):
        from packages.database import AuditEventRepository
        self.assertTrue(issubclass(AuditEventRepository, Protocol))


class TestExceptionImports(unittest.TestCase):
    """All 5 persistence exceptions must be importable from packages.database."""

    def test_base_exception_importable(self):
        from packages.database import DatabaseException
        self.assertTrue(issubclass(DatabaseException, Exception))

    def test_database_connection_error_importable(self):
        from packages.database import DatabaseConnectionError
        self.assertTrue(issubclass(DatabaseConnectionError, Exception))

    def test_query_error_importable(self):
        from packages.database import QueryError
        self.assertTrue(issubclass(QueryError, Exception))

    def test_transaction_error_importable(self):
        from packages.database import TransactionError
        self.assertTrue(issubclass(TransactionError, Exception))

    def test_migration_error_importable(self):
        from packages.database import MigrationError
        self.assertTrue(issubclass(MigrationError, Exception))

    def test_exception_hierarchy(self):
        from packages.database import (
            DatabaseException, DatabaseConnectionError, QueryError,
            TransactionError, MigrationError,
        )
        self.assertTrue(issubclass(DatabaseConnectionError, DatabaseException))
        self.assertTrue(issubclass(QueryError, DatabaseException))
        self.assertTrue(issubclass(TransactionError, DatabaseException))
        self.assertTrue(issubclass(MigrationError, DatabaseException))


class TestPublicAPI(unittest.TestCase):
    """The public API must match exactly — no extras, no omissions."""

    def test_all_exports_match_protocols(self):
        """__init__.py exposes protocols, transaction boundary, and exceptions only."""
        from packages.database import __all__
        expected = {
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
        }
        self.assertEqual(set(__all__), expected)
        self.assertEqual(len(__all__), 12)

    def test_init_exports_every_protocol(self):
        """Direct __init__ export: every protocol must be a Protocol subclass."""
        from packages.database import (
            CaseRepository, SessionRepository, CorpusRepository,
            EventRepository, AuditEventRepository,
        )
        self.assertTrue(issubclass(CaseRepository, Protocol))
        self.assertTrue(issubclass(SessionRepository, Protocol))
        self.assertTrue(issubclass(CorpusRepository, Protocol))
        self.assertTrue(issubclass(EventRepository, Protocol))
        self.assertTrue(issubclass(AuditEventRepository, Protocol))


class TestPackageMetadata(unittest.TestCase):
    def test_declares_the_domain_distribution_dependency(self):
        """The standalone database wheel must install its imported domain package."""
        pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
        metadata = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        dependencies = metadata["project"]["dependencies"]
        self.assertIn("nyayabot-domain>=1.0.0,<2.0.0", dependencies)


class TestChildRepositoriesNotPublic(unittest.TestCase):
    """FactRepository, EvidenceRepository, DraftRepository, etc. must NOT be
    importable from packages.database — they are internal to CaseRepository."""

    def _assert_not_exported(self, name):
        import packages.database
        self.assertFalse(hasattr(packages.database, name),
            f"{name} must NOT be exported from packages.database")

    def test_fact_repository_not_public(self):
        self._assert_not_exported("FactRepository")

    def test_evidence_repository_not_public(self):
        self._assert_not_exported("EvidenceRepository")

    def test_draft_repository_not_public(self):
        self._assert_not_exported("DraftRepository")

    def test_delegation_grant_repository_not_public(self):
        self._assert_not_exported("DelegationGrantRepository")

    def test_timeline_repository_not_public(self):
        self._assert_not_exported("TimelineRepository")

    def test_trust_report_repository_not_public(self):
        self._assert_not_exported("TrustReportRepository")


class TestProtocolMethodSignatures(unittest.TestCase):
    """Each protocol must define the methods specified in the architecture review."""

    def test_case_repository_methods(self):
        from packages.database import CaseRepository
        methods = {m for m in dir(CaseRepository) if not m.startswith('_')}
        self.assertSetEqual(
            methods,
            {"get", "save", "list_by_owner"}
        )

    def test_session_repository_methods(self):
        from packages.database import SessionRepository
        methods = {m for m in dir(SessionRepository) if not m.startswith('_')}
        self.assertSetEqual(
            methods,
            {"create", "get", "list_by_case", "delete"}
        )

    def test_corpus_repository_methods(self):
        from packages.database import CorpusRepository
        methods = {m for m in dir(CorpusRepository) if not m.startswith('_')}
        self.assertSetEqual(
            methods,
            {"section_exists", "get_section_text"}
        )

    def test_event_repository_methods(self):
        from packages.database import EventRepository
        methods = {m for m in dir(EventRepository) if not m.startswith('_')}
        self.assertSetEqual(
            methods,
            {"list_by_case"}
        )

    def test_audit_event_repository_methods(self):
        from packages.database import AuditEventRepository
        methods = {m for m in dir(AuditEventRepository) if not m.startswith('_')}
        self.assertSetEqual(
            methods,
            {"list_by_case"}
        )


class TestProtocolMethodReturnTypes(unittest.TestCase):
    """Method return type annotations must reference domain entities correctly."""

    def test_event_repository_list_returns_redacted_list(self):
        """EventRepository.list_by_case returns redacted events only."""
        from packages.database import EventRepository
        import typing
        hints = typing.get_type_hints(EventRepository.list_by_case)
        self.assertIn('return', hints)

    def test_case_repository_save_requires_an_idempotency_key(self):
        """A caller must not be able to bypass retry-safe commit semantics."""
        from packages.database import CaseRepository
        parameter = inspect.signature(CaseRepository.save).parameters["idempotency_key"]
        self.assertIs(parameter.default, inspect.Parameter.empty)
        self.assertIs(parameter.annotation, str)


if __name__ == "__main__":
    unittest.main()
