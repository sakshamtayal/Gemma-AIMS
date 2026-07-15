"""Unit tests for exact-match retrieval engine configurations."""

import asyncio
import unittest
from packages.database.interfaces import CorpusRepository
from packages.rag.engine.exact_lookup import SQLiteRetrievalEngine
from packages.rag.interfaces import RAGQuery


class MockRepo(CorpusRepository):
    def __init__(self, key: str, value: str):
        self._key = key
        self._value = value

    def section_exists(self, statute_id: str) -> bool:
        return statute_id == self._key

    def get_section_text(self, statute_id: str) -> str:
        return self._value if statute_id == self._key else ""


class TestRAGRetriever(unittest.TestCase):

    def test_match_exact_citation_found(self):
        repo = MockRepo("BNS_Section 302", "Section 302: Murder punishment.")
        engine = SQLiteRetrievalEngine(repo)

        chunk = asyncio.run(engine.match_exact_citation("BNS Section 302"))
        self.assertIsNotNone(chunk)
        if chunk:
            self.assertEqual(chunk.chunk_id, "BNS_Section 302")
            self.assertEqual(chunk.content, "Section 302: Murder punishment.")
            self.assertEqual(chunk.source_collection, "BNS")
            self.assertEqual(chunk.title, "Section 302")

    def test_match_exact_citation_not_found(self):
        repo = MockRepo("BNS_Section 302", "Section 302: Murder punishment.")
        engine = SQLiteRetrievalEngine(repo)

        chunk = asyncio.run(engine.match_exact_citation("BNSS Section 438"))
        self.assertIsNone(chunk)

if __name__ == "__main__":
    unittest.main()
