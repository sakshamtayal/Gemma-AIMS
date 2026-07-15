"""Unit tests for corpus package activations and manifests verification."""

import os
import json
import tempfile
import unittest
from packages.rag.corpus.validator import CorpusValidator, calculate_sha256
from packages.rag.errors import CorpusActivationError


class TestRAGCorpusValidator(unittest.TestCase):

    def test_calculate_sha256_reproducible(self):
        with tempfile.NamedTemporaryFile(delete=False) as tmp:
            tmp.write(b"reproducible payload content")
            tmp_path = tmp.name

        try:
            h1 = calculate_sha256(tmp_path)
            h2 = calculate_sha256(tmp_path)
            self.assertEqual(h1, h2)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    def test_validate_bundle_mismatch_raises(self):
        with tempfile.NamedTemporaryFile(delete=False) as tmp:
            tmp.write(b"content")
            tmp_path = tmp.name

        validator = CorpusValidator()
        try:
            with self.assertRaises(CorpusActivationError):
                validator.validate_bundle(tmp_path, "wrongchecksummarker")
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    def test_validate_manifest_malformed_raises(self):
        with tempfile.NamedTemporaryFile(delete=False) as tmp:
            tmp.write(b"{invalid_json")
            tmp_path = tmp.name

        validator = CorpusValidator()
        try:
            with self.assertRaises(CorpusActivationError):
                validator.validate_manifest(tmp_path, os.path.dirname(tmp_path))
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

if __name__ == "__main__":
    unittest.main()
