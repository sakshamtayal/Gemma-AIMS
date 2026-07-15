"""Dependency rules for the database persistence package.

The database layer must remain independent of adapters, services, frameworks,
and any package outside packages.domain + the Python standard library.

This test uses AST-level analysis — it does not import the package,
so a misconfigured PYTHONPATH cannot hide violations.
"""

import ast
from pathlib import Path
import unittest


DATABASE_ROOT = Path(__file__).resolve().parents[1]

# Modules the database package is allowed to import.
# "packages" is the shared namespace for all NyayaBot packages.
# "packages.domain" is allowed.  packages.api, packages.ai, etc. are NOT.
STDLIB_MODULES = {
    "abc", "ast", "asyncio", "base64", "collections", "contextlib",
    "copy", "dataclasses", "datetime", "enum", "functools", "hashlib",
    "inspect", "io", "itertools", "json", "logging", "os", "pathlib", "re",
    "sqlite3", "struct", "subprocess", "sys", "tempfile", "threading", "time",
    "tomllib", "types", "typing", "typing_extensions", "unittest", "uuid", "warnings", "zoneinfo",
}

# Domain-level modules that the database package may reference.
# These are part of the same project and listed in the architecture docs.
ALLOWED_PACKAGES = {
    "packages",
    "packages.domain",
    "packages.database",
}


class TestDatabasePackageBoundaries(unittest.TestCase):
    """The database package must depend only on packages.domain and the stdlib."""

    def test_database_depends_only_on_domain_and_stdlib(self):
        violations = []
        for path in DATABASE_ROOT.glob("*.py"):
            if path.name == "__init__.py":
                continue
            self._check_file(path, violations)
        self.assertEqual(
            [], violations,
            "Database dependency boundary violated:\n" + "\n".join(violations)
        )

    def _check_file(self, path: Path, violations: list):
        source = path.read_text(encoding="utf-8")
        # Filter out lines that are clearly inside docstrings or comments.
        # The AST parser handles this automatically.
        tree = ast.parse(source, filename=str(path))

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    if root not in STDLIB_MODULES and alias.name not in ALLOWED_PACKAGES:
                        self._check_package_prefix(alias.name, path, violations)
            elif isinstance(node, ast.ImportFrom):
                if node.module is None:
                    continue
                root = node.module.split(".")[0]
                if root not in STDLIB_MODULES:
                    self._check_package_prefix(node.module, path, violations)
                # Reject imports from other nyayabot packages
                if (root == "packages"
                        and node.module not in ALLOWED_PACKAGES
                        and not node.module.startswith("packages.domain.")
                        and not node.module.startswith("packages.database.")):
                    violations.append(f"{path.name}: from {node.module}")

    def _check_package_prefix(self, module: str, path: Path, violations: list):
        """Only packages.domain.* or packages.database.* are allowed."""
        if module.startswith("packages.domain") or module.startswith("packages.database"):
            return
        violations.append(f"{path.name}: import {module}")

    def test_no_framework_imports(self):
        """Ban heavyweight frameworks that would violate offline-first."""
        for path in DATABASE_ROOT.glob("*.py"):
            if path.name == "__init__.py":
                continue
            source = path.read_text(encoding="utf-8")
            banned = ["sqlalchemy", "alembic", "django", "pydantic", "fastapi", "flask"]
            for word in banned:
                self.assertNotIn(
                    word, source.lower(),
                    f"{path.name} imports banned framework: {word}"
                )

    def test_tests_have_same_boundaries(self):
        """Test files must also obey the same import rules."""
        violations = []
        tests_dir = DATABASE_ROOT / "tests"
        if not tests_dir.is_dir():
            return
        for path in tests_dir.glob("*.py"):
            if path.name == "__init__.py":
                continue
            self._check_file(path, violations)
        self.assertEqual(
            [], violations,
            "Test dependency boundary violated:\n" + "\n".join(violations)
        )


if __name__ == "__main__":
    unittest.main()
