"""Tests for the RagConfig dataclass."""

import unittest
from packages.rag.config import RagConfig


class TestRagConfig(unittest.TestCase):
    def test_defaults(self):
        c = RagConfig()
        self.assertEqual(c.chunk_size_tokens, 512)
        self.assertEqual(c.chunk_overlap_tokens, 64)
        self.assertEqual(c.min_chunk_tokens, 32)
        self.assertEqual(c.embedder_type, "local")
        self.assertEqual(c.embedding_dim, 768)
        self.assertEqual(c.store_type, "faiss")
        self.assertEqual(c.top_k_final, 5)
        self.assertAlmostEqual(c.rerank_threshold, 0.3)
        self.assertTrue(c.citation_effective_date_check)
        self.assertTrue(c.citation_jurisdiction_check)

    def test_override(self):
        c = RagConfig(chunk_size_tokens=256, embedding_dim=384, store_type="pgvector")
        self.assertEqual(c.chunk_size_tokens, 256)
        self.assertEqual(c.embedding_dim, 384)
        self.assertEqual(c.store_type, "pgvector")

    def test_allowed_authority_classes_default(self):
        c = RagConfig()
        self.assertIn("statute", c.allowed_authority_classes)
        self.assertIn("judgment", c.allowed_authority_classes)

    def test_allowed_authority_classes_independent_instances(self):
        c1 = RagConfig()
        c2 = RagConfig()
        c1.allowed_authority_classes.append("custom")
        self.assertNotIn("custom", c2.allowed_authority_classes)

    def test_performance_budgets_positive(self):
        c = RagConfig()
        self.assertGreater(c.retrieval_timeout_ms, 0)
        self.assertGreater(c.citation_timeout_ms, 0)


if __name__ == "__main__":
    unittest.main()
