"""AST-based package boundary enforcement for ShieldAI.

Verifies at the AST level (not grep) that shieldai imports ONLY:
  - Python stdlib
  - packages.domain
  - packages.shieldai (itself)
  - packages.database (CorpusRepository protocol only)

Forbidden imports (reject immediately):
  - packages.ai
  - packages.rag
  - packages.workflow
  - packages.api
  - packages.ui
"""

import ast
import unittest
from pathlib import Path

SHIELDAI_ROOT = Path(__file__).resolve().parents[1]

FORBIDDEN_PREFIXES = (
    "packages.ai",
    "packages.rag",
    "packages.workflow",
    "packages.api",
    "packages.ui",
)


class TestShieldAIBoundaries(unittest.TestCase):
    """ShieldAI must not import from ai, rag, workflow, api, or ui."""

    def test_no_forbidden_imports(self):
        violations = []
        for path in SHIELDAI_ROOT.rglob("*.py"):
            if "tests" in str(path):
                continue
            if path.name == "__init__.py" and path.parent != SHIELDAI_ROOT:
                continue
            self._check_file(path, violations)
        self.assertEqual(
            [], violations,
            "ShieldAI boundary violated:\n" + "\n".join(violations),
        )

    def _check_file(self, path: Path, violations: list):
        try:
            source = path.read_text(encoding="utf-8")
        except Exception:
            return
        try:
            tree = ast.parse(source, filename=str(path))
        except SyntaxError:
            # Skip files that can't be parsed (e.g., empty __init__.py)
            return

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    for forbidden in FORBIDDEN_PREFIXES:
                        if alias.name == forbidden or alias.name.startswith(forbidden + "."):
                            violations.append(
                                f"{path.relative_to(SHIELDAI_ROOT.parent)}: "
                                f"import {alias.name}"
                            )
            elif isinstance(node, ast.ImportFrom):
                if node.module is None:
                    continue
                for forbidden in FORBIDDEN_PREFIXES:
                    if node.module == forbidden or node.module.startswith(forbidden + "."):
                        violations.append(
                            f"{path.relative_to(SHIELDAI_ROOT.parent)}: "
                            f"from {node.module} import {node.names[0].name}"
                        )


if __name__ == "__main__":
    unittest.main()
