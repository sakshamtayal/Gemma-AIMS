"""Tests for the LegalChunker."""

import unittest
from packages.rag.chunker import LegalChunker, _estimate_tokens, _split_by_pattern, _SECTION_RE
from packages.rag.errors import ChunkingError


class TestEstimateTokens(unittest.TestCase):
    def test_ascii(self):
        self.assertEqual(_estimate_tokens("abcd"), 1)
        self.assertEqual(_estimate_tokens("abcdefgh"), 2)

    def test_non_ascii(self):
        hindi = "अधिकार"
        self.assertEqual(_estimate_tokens(hindi), len(hindi))


class TestSplitByPattern(unittest.TestCase):
    def test_splits_on_sections(self):
        text = "Preamble.\nSection 1. Short title.\nSection 2. Definitions."
        parts = _split_by_pattern(text, _SECTION_RE)
        self.assertGreater(len(parts), 1)

    def test_no_match_single_part(self):
        parts = _split_by_pattern("No headings here.", _SECTION_RE)
        self.assertEqual(len(parts), 1)


class TestLegalChunker(unittest.TestCase):
    def setUp(self):
        self.chunker = LegalChunker(chunk_size_tokens=64, chunk_overlap_tokens=8, min_chunk_tokens=4)

    def test_empty_raises(self):
        with self.assertRaises(ChunkingError):
            self.chunker.chunk("", "BNS")

    def test_whitespace_raises(self):
        with self.assertRaises(ChunkingError):
            self.chunker.chunk("   \n\t  ", "BNS")

    def test_section_split(self):
        text = ("Section 1. Short title. This Act may be called BNS 2023. "
                "Section 2. Definitions. In this Sanhita, unless context requires. "
                "Section 3. Construction. Provisions shall be construed strictly.")
        chunks = self.chunker.chunk(text, "BNS")
        self.assertGreater(len(chunks), 0)
        for c in chunks:
            self.assertGreater(len(c), 0)

    def test_hindi_danda(self):
        text = "अधिकार है। यह एक वाक्य है। दूसरा वाक्य है।"
        chunks = self.chunker.chunk(text, "BNS-hi", language="hi")
        self.assertGreater(len(chunks), 0)

    def test_sentence_fallback(self):
        text = "First sentence. Second sentence. Third sentence."
        chunks = self.chunker.chunk(text, "note")
        self.assertGreater(len(chunks), 0)

    def test_returns_list(self):
        self.assertIsInstance(self.chunker.chunk("Some content here.", "x"), list)

    def test_deterministic(self):
        text = "Section 1. First. Section 2. Second."
        self.assertEqual(self.chunker.chunk(text, "BNS"), self.chunker.chunk(text, "BNS"))


if __name__ == "__main__":
    unittest.main()
