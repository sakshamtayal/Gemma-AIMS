"""Unit tests for RAG exception definitions."""

import unittest
from packages.rag.errors import (
    RAGException,
    CorpusActivationError,
    CitationResolutionError,
    QueryDecompositionError,
)

class TestRAGErrors(unittest.TestCase):
    def test_errors_inherit_base(self):
        self.assertTrue(issubclass(CorpusActivationError, RAGException))
        self.assertTrue(issubclass(CitationResolutionError, RAGException))
        self.assertTrue(issubclass(QueryDecompositionError, RAGException))

    def test_exception_string_message(self):
        exc = CorpusActivationError("Integrity check failed")
        self.assertEqual(str(exc), "Integrity check failed")

if __name__ == "__main__":
    unittest.main()
