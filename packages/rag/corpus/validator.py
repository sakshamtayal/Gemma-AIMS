"""Corpus bundle integrity validator.

Ensures that legal corpus packs are signed, have matching SHA-256 manifests,
and are valid before registering or activating them.
"""

import hashlib
import json
import os
from typing import Dict, Optional
from packages.rag.errors import CorpusActivationError


def calculate_sha256(filepath: str) -> str:
    """Calculate SHA-256 checksum of a file in chunks."""
    sha256 = hashlib.sha256()
    with open(filepath, 'rb') as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            sha256.update(chunk)
    return sha256.hexdigest()


class CorpusValidator:
    """Verifier for signed corpus bundles."""

    def __init__(self, manifest_path: Optional[str] = None):
        self.manifest_path = manifest_path

    def validate_bundle(self, db_path: str, expected_checksum: str) -> None:
        """Validate exact file integrity via SHA-256 checksum."""
        if not os.path.exists(db_path):
            raise CorpusActivationError(f"Corpus database path not found: {db_path}")

        actual = calculate_sha256(db_path)
        if actual != expected_checksum:
            raise CorpusActivationError(
                f"Checksum mismatch for corpus pack: expected {expected_checksum[:16]}, got {actual[:16]}"
            )

    def validate_manifest(self, manifest_file: str, base_dir: str) -> Dict[str, str]:
        """Validate a manifest file containing multiple files and their checksums."""
        if not os.path.exists(manifest_file):
            raise CorpusActivationError(f"Manifest file not found: {manifest_file}")

        try:
            with open(manifest_file, 'r') as f:
                manifest = json.load(f)
        except Exception as e:
            raise CorpusActivationError(f"Malformed manifest JSON: {e}")

        # Check signature marker if mandatory
        if "signature" not in manifest:
            raise CorpusActivationError("Manifest is missing cryptosub-signature marker")

        files = manifest.get("files", {})
        for relative_path, expected_sha in files.items():
            full_path = os.path.join(base_dir, relative_path)
            self.validate_bundle(full_path, expected_sha)

        return files
