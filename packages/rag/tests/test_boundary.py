"""Boundary tests — AST scan to enforce package import rules.

RAG may import from: packages.domain, packages.database, stdlib, allowed libs.
RAG must NOT import from: packages.ai, packages.shieldai, packages.workflow,
packages.api, packages.ui.
"""

import ast
import os
import unittest


_ALLOWED_PREFIXES = ("packages.domain", "packages.database", "packages.rag")
_FORBIDDEN_PREFIXES = (
    "packages.ai", "packages.shieldai", "packages.workflow",
    "packages.api", "packages.ui",
)


def _walk_py_files(pkg_dir: str):
    for root, dirs, files in os.walk(pkg_dir):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".venv")]
        for f in files:
            if f.endswith(".py") and not f.startswith("test_"):
                yield os.path.join(root, f)


def _is_allowed_package(module_name: str) -> bool:
    """Check full module path, not just root segment."""
    return any(module_name.startswith(p) for p in _ALLOWED_PREFIXES)


def _is_forbidden_package(module_name: str) -> bool:
    return any(module_name.startswith(p) for p in _FORBIDDEN_PREFIXES)


class TestRAGBoundary(unittest.TestCase):
    def test_no_forbidden_imports(self):
        rag_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        violations = []

        for py_file in _walk_py_files(rag_dir):
            with open(py_file, "r", encoding="utf-8") as f:
                try:
                    tree = ast.parse(f.read(), filename=py_file)
                except SyntaxError as e:
                    violations.append(f"{os.path.basename(py_file)}: SyntaxError {e}")
                    continue

            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name.startswith("packages."):
                            if _is_forbidden_package(alias.name):
                                violations.append(f"{os.path.basename(py_file)}: import {alias.name}")
                            elif not _is_allowed_package(alias.name):
                                violations.append(f"{os.path.basename(py_file)}: import {alias.name} (not in allowed list)")
                elif isinstance(node, ast.ImportFrom):
                    if node.module is None:
                        continue
                    if node.module.startswith("packages."):
                        if _is_forbidden_package(node.module):
                            violations.append(f"{os.path.basename(py_file)}: from {node.module}")
                        elif not _is_allowed_package(node.module):
                            violations.append(f"{os.path.basename(py_file)}: from {node.module} (not in allowed list)")

        self.assertEqual(
            violations, [],
            f"RAG package boundary violated:\n" + "\n".join(violations),
        )

    def test_database_import_only_in_engine(self):
        """packages.database may only be imported by engine/exact_lookup.py."""
        rag_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        violators = []

        for py_file in _walk_py_files(rag_dir):
            rel = os.path.relpath(py_file, rag_dir)
            # Only engine/exact_lookup.py may import from packages.database
            if rel == os.path.join("engine", "exact_lookup.py"):
                continue
            with open(py_file, "r", encoding="utf-8") as f:
                try:
                    tree = ast.parse(f.read(), filename=py_file)
                except SyntaxError:
                    continue
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("packages.database"):
                    violators.append(rel)
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name.startswith("packages.database"):
                            violators.append(rel)

        self.assertEqual(
            violators, [],
            f"packages.database imported outside engine/exact_lookup.py: {violators}",
        )


if __name__ == "__main__":
    unittest.main()
