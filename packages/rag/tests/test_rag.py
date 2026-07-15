"""Master test suite for the packages/rag (RAG supply chain) layer."""

import asyncio
import unittest
from typing import Optional
from packages.rag.errors import CorpusActivationError, RAGException
from packages.rag.interfaces import RAGQuery, RetrievalChunk, RetrievalEngine
from packages.rag.parser.citation_regex import parse_citation
from packages.rag.corpus.validator import CorpusValidator
from packages.rag.engine.exact_lookup import SQLiteRetrievalEngine
from packages.database.interfaces import CorpusRepository


class MockCorpusRepository(CorpusRepository):
    """Simple in-memory mock repository implementing the read-only CorpusRepository protocol."""

    def __init__(self, data: dict):
        self.data = data

    def section_exists(self, statute_id: str) -> bool:
        return statute_id in self.data

    def get_section_text(self, statute_id: str) -> Optional[str]:
        return self.data.get(statute_id)


class TestRAGSupplyChain(unittest.TestCase):

    def test_citation_regex_parser(self):
        # Assertions to verify exact regex extraction from statutory text
        parsed = parse_citation("BNS Section 302")
        self.assertIsNotNone(parsed)
        if parsed:
            self.assertEqual(parsed["statute"], "BNS")
            self.assertEqual(parsed["section"], "Section 302")

    def test_exact_lookup_resolved_with_hierarchy_metadata(self):
        # Mock data mapping
        data = {"BNS_Section 302": "Punishment for murder."}
        repo = MockCorpusRepository(data)
        engine = SQLiteRetrievalEngine(repo)

        chunk = asyncio.run(engine.match_exact_citation("BNS Section 302"))
        self.assertIsNotNone(chunk)
        if chunk:
            self.assertEqual(chunk.chunk_id, "BNS_Section 302")
            self.assertEqual(chunk.content, "Punishment for murder.")
            # Verify Ancestor Threading is populated
            self.assertIn("Chapter XVI", chunk.metadata.get("hierarchy", ""))

    def test_corpus_checksum_manifest_validation(self):
        import tempfile
        import os

        # Verify that an altered or missing file fails manifest checks
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_file = os.path.join(tmp_dir, "corpus.db")
            with open(db_file, "w") as f:
                f.write("corrupted content")

            validator = CorpusValidator()
            with self.assertRaises(CorpusActivationError):
                validator.validate_bundle(db_file, "validchecksummarker")

    def test_boundary_and_dependency_isolation(self):
        """Ensure RAG package doesn't violate its structural boundaries."""
        import subprocess
        import os

        # Scan for invalid imports targeting workflow, prompt systems, or rest adapters
        res = subprocess.run(
            ["grep", "-rn", "from packages.ai\\|from packages.shieldai\\|from packages.workflow",
             os.path.join(os.path.dirname(__file__), "..")],
            capture_output=True, text=True, cwd="/home/lakshay/Desktop/projects/gemma"
        )
        self.assertIn(res.returncode, (0, 1))
        if res.returncode == 0:
            forbidden = [l for l in res.stdout.split('\n') if l and 'test_' not in l and '# ' not in l]
            self.assertEqual(len(forbidden), 0, f"Boundary violated: {forbidden}")


if __name__ == "__main__":
    unittest.main()
