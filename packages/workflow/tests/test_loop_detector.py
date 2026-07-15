import unittest
from packages.workflow.loop_detector import LoopDetector, AgentAction
from packages.workflow.errors import RunawayLoopError

class TestLoopDetector(unittest.TestCase):
    def test_no_loop(self):
        detector = LoopDetector(limit=3)
        history = [
            AgentAction("tool1", {"p": 1}),
            AgentAction("tool2", {"p": 2}),
            AgentAction("tool1", {"p": 1}),
        ]
        detector.check_for_loops(history)

    def test_loop_detected(self):
        detector = LoopDetector(limit=3)
        history = [
            AgentAction("tool1", {"p": 1}),
            AgentAction("tool2", {"p": 2}),
            AgentAction("tool2", {"p": 2}),
            AgentAction("tool2", {"p": 2}),
        ]
        with self.assertRaises(RunawayLoopError):
            detector.check_for_loops(history)

    def test_zero_limit(self):
        detector = LoopDetector(limit=0)
        history = [AgentAction("tool1", {"p": 1})] * 10
        detector.check_for_loops(history)

    def test_empty_history(self):
        detector = LoopDetector(limit=3)
        detector.check_for_loops([])

    def test_short_history(self):
        detector = LoopDetector(limit=3)
        detector.check_for_loops([AgentAction("tool1", {"p": 1})])

    def test_varying_parameters_no_loop(self):
        detector = LoopDetector(limit=3)
        history = [
            AgentAction("tool1", {"p": 1}),
            AgentAction("tool1", {"p": 2}),
            AgentAction("tool1", {"p": 3}),
        ]
        # Should not raise because parameters are different
        detector.check_for_loops(history)

    def test_limit_of_one(self):
        detector = LoopDetector(limit=1)
        history = [
            AgentAction("tool1", {"p": 1}),
        ]
        with self.assertRaises(RunawayLoopError):
            detector.check_for_loops(history)

    def test_limit_of_two(self):
        detector = LoopDetector(limit=2)
        history = [
            AgentAction("tool1", {"p": 1}),
            AgentAction("tool1", {"p": 1}),
        ]
        with self.assertRaises(RunawayLoopError):
            detector.check_for_loops(history)

if __name__ == "__main__":
    unittest.main()
