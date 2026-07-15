"""Tests for embedder adapters."""

import math
import unittest
from unittest.mock import patch, MagicMock

from packages.rag.embedder.base import EmbedderAdapter
from packages.rag.embedder.local import LocalEmbedderAdapter, _stub_embed
from packages.rag.embedder.remote import RemoteEmbedderAdapter
from packages.rag.errors import EmbeddingError


class TestStubEmbed(unittest.TestCase):
    def test_dim(self):
        self.assertEqual(len(_stub_embed("hello", dim=64)), 64)

    def test_l2_normalized(self):
        v = _stub_embed("test", dim=32)
        self.assertAlmostEqual(math.sqrt(sum(x*x for x in v)), 1.0, places=5)

    def test_deterministic(self):
        self.assertEqual(_stub_embed("x", 16), _stub_embed("x", 16))

    def test_different_texts(self):
        self.assertNotEqual(_stub_embed("a", 16), _stub_embed("b", 16))


class TestLocalEmbedder(unittest.TestCase):
    def test_default_dim(self):
        self.assertEqual(LocalEmbedderAdapter().embedding_dim(), 384)

    def test_empty(self):
        self.assertEqual(LocalEmbedderAdapter(dim=64).embed([]), [])

    def test_shape(self):
        adapter = LocalEmbedderAdapter(dim=32)
        r = adapter.embed(["hello", "world"])
        self.assertEqual(len(r), 2)
        self.assertTrue(all(len(v) == adapter.embedding_dim() for v in r))


class TestRemoteEmbedder(unittest.TestCase):
    def test_dim(self):
        self.assertEqual(RemoteEmbedderAdapter("http://x", dim=512).embedding_dim(), 512)

    def test_empty(self):
        self.assertEqual(RemoteEmbedderAdapter("http://x").embed([]), [])

    def test_failure_raises(self):
        with self.assertRaises(EmbeddingError):
            RemoteEmbedderAdapter("http://localhost:1", timeout_s=0.5).embed(["t"])

    def test_openai_schema(self):
        adapter = RemoteEmbedderAdapter("http://x", dim=4)
        mock = MagicMock()
        mock.json.return_value = {"data": [{"embedding": [0.1, 0.2, 0.3, 0.4]}]}
        mock.raise_for_status = MagicMock()
        with patch("packages.rag.embedder.remote.requests.post", return_value=mock):
            self.assertEqual(adapter.embed(["t"]), [[0.1, 0.2, 0.3, 0.4]])

    def test_flat_schema(self):
        adapter = RemoteEmbedderAdapter("http://x", dim=3)
        mock = MagicMock()
        mock.json.return_value = {"embeddings": [[1.0, 2.0, 3.0]]}
        mock.raise_for_status = MagicMock()
        with patch("packages.rag.embedder.remote.requests.post", return_value=mock):
            self.assertEqual(adapter.embed(["x"]), [[1.0, 2.0, 3.0]])


if __name__ == "__main__":
    unittest.main()
