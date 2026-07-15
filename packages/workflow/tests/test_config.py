import unittest
from packages.workflow.config import WorkflowConfig

class TestWorkflowConfig(unittest.TestCase):
    def test_defaults(self):
        cfg = WorkflowConfig()
        self.assertEqual(cfg.max_steps, 15)
        self.assertEqual(cfg.loop_detection_window, 3)
        self.assertEqual(cfg.default_tool_timeout_s, 30.0)
        self.assertTrue(cfg.input_guard_enabled)
        self.assertTrue(cfg.intermediate_guard_enabled)
        self.assertTrue(cfg.output_guard_enabled)
        self.assertTrue(cfg.transactional_commit)

    def test_override_max_steps(self):
        cfg = WorkflowConfig(max_steps=5)
        self.assertEqual(cfg.max_steps, 5)

    def test_override_loop_detection_window(self):
        cfg = WorkflowConfig(loop_detection_window=10)
        self.assertEqual(cfg.loop_detection_window, 10)

    def test_override_tool_timeout(self):
        cfg = WorkflowConfig(default_tool_timeout_s=5.0)
        self.assertEqual(cfg.default_tool_timeout_s, 5.0)

    def test_disable_input_guard(self):
        cfg = WorkflowConfig(input_guard_enabled=False)
        self.assertFalse(cfg.input_guard_enabled)

    def test_disable_intermediate_guard(self):
        cfg = WorkflowConfig(intermediate_guard_enabled=False)
        self.assertFalse(cfg.intermediate_guard_enabled)

    def test_disable_output_guard(self):
        cfg = WorkflowConfig(output_guard_enabled=False)
        self.assertFalse(cfg.output_guard_enabled)

    def test_disable_transactional_commit(self):
        cfg = WorkflowConfig(transactional_commit=False)
        self.assertFalse(cfg.transactional_commit)

if __name__ == "__main__":
    unittest.main()
