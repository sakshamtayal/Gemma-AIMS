"""Dependency rules for the immutable domain kernel."""

import ast
from pathlib import Path
import unittest


DOMAIN_ROOT = Path(__file__).resolve().parents[1]
STDLIB_MODULES = {
    "collections", "dataclasses", "datetime", "enum", "json", "pathlib",
    "types", "typing", "uuid", "zoneinfo",
}


class TestDomainPackageBoundaries(unittest.TestCase):
    def test_domain_depends_only_on_stdlib_and_itself(self):
        """Domain must remain independent of adapters, services, and frameworks."""
        violations = []
        for path in DOMAIN_ROOT.glob("*.py"):
            if path.name == "__init__.py":
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        root = alias.name.split(".")[0]
                        if root not in STDLIB_MODULES and root != "packages":
                            violations.append(f"{path.name}: import {alias.name}")
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    root = node.module.split(".")[0]
                    if root not in STDLIB_MODULES and root != "packages":
                        violations.append(f"{path.name}: from {node.module}")
                    if root == "packages" and not node.module.startswith("packages.domain"):
                        violations.append(f"{path.name}: from {node.module}")
        self.assertEqual([], violations, "Domain dependency boundary violated:\n" + "\n".join(violations))
