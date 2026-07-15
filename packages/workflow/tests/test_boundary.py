import ast
import os
import unittest


class TestWorkflowBoundary(unittest.TestCase):
    def test_no_forbidden_imports(self):
        """Enforces that packages/workflow does not import from api or ui layers."""
        forbidden = ("packages.api", "packages.ui")
        workflow_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        violations = []

        for root, _, files in os.walk(workflow_dir):
            for file in files:
                if not file.endswith(".py") or file.startswith("test_"):
                    continue
                path = os.path.join(root, file)
                with open(path, "r", encoding="utf-8") as f:
                    try:
                        tree = ast.parse(f.read(), filename=path)
                    except SyntaxError:
                        continue
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for name in node.names:
                            if any(name.name.startswith(f) for f in forbidden):
                                violations.append(f"{file}: import {name.name}")
                    elif isinstance(node, ast.ImportFrom) and node.module:
                        if any(node.module.startswith(f) for f in forbidden):
                            violations.append(f"{file}: from {node.module} import ...")

        self.assertEqual(
            violations, [],
            f"Forbidden imports detected in packages/workflow:\n" + "\n".join(violations)
        )

if __name__ == "__main__":
    unittest.main()
