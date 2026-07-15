"""Tests for RAG interface data schemas."""

import unittest
from datetime import date

from packages.rag.interfaces import (
    RetrievalChunk, RAGQuery, RetrievalEngine,
    LegalChunk, CitationVerdict, EvidenceBundle,
    SourceMetadata, CorpusVersion,
    EmbedderAdapter, VectorStoreAdapter,
)


class TestRetrievalChunk(unittest.TestCase):
    def test_construction(self):
        c = RetrievalChunk(chunk_id="x", source_collection="BNS",
                          parent_section_id=None, title="t", content="c")
        self.assertEqual(c.chunk_id, "x")
        self.assertEqual(c.cross_references, [])

    def test_frozen(self):
        c = RetrievalChunk(chunk_id="x", source_collection="y", parent_section_id=None, title="t", content="c")
        with self.assertRaises((AttributeError, Exception)):
            c.chunk_id = "z"


class TestRAGQuery(unittest.TestCase):
    def test_defaults(self):
        q = RAGQuery(text="rights?")
        self.assertEqual(q.jurisdiction, "IN")
        self.assertEqual(q.max_results, 5)


class TestABCs(unittest.TestCase):
    def test_engine_abstract(self):
        with self.assertRaises(TypeError):
            RetrievalEngine()

    def test_embedder_abstract(self):
        with self.assertRaises(TypeError):
            EmbedderAdapter()

    def test_vector_store_abstract(self):
        with self.assertRaises(TypeError):
            VectorStoreAdapter()


class TestLegalChunk(unittest.TestCase):
    def test_construction(self):
        c = LegalChunk(chunk_id="x", corpus_id="bns-v1", corpus_version="1.0",
                       source_ref="BNS s.302", jurisdiction="IN-DL",
                       effective_from=date(2024,1,1), effective_until=None,
                       language="en", text="t", authority_class="statute", checksum="c")
        self.assertEqual(c.authority_class, "statute")


class TestEvidenceBundle(unittest.TestCase):
    def test_construction(self):
        b = EvidenceBundle(query_id="q", jurisdiction="IN", query_date=date(2024,1,1),
                          candidates=[], citations=[], gaps=[], corpus_release_id="r", retrieval_latency_ms=1.0)
        self.assertEqual(b.query_id, "q")


class TestCorpusVersion(unittest.TestCase):
    def test_construction(self):
        m = SourceMetadata(source_id="s", issuer="Gov", canonical_ref="BNS", source_class="gazette",
                          jurisdiction="IN", language="en", effective_from=date(2024,1,1),
                          effective_until=None, checksum="c", license="public")
        v = CorpusVersion(corpus_id="bns", version="1.0", release_id="r", checksum="c", chunk_count=100, sources=(m,))
        self.assertEqual(v.chunk_count, 100)


if __name__ == "__main__":
    unittest.main()
