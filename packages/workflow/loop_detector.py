from dataclasses import dataclass
from typing import List
from packages.workflow.errors import RunawayLoopError


@dataclass
class AgentAction:
    tool_name: str
    parameters: dict
    thought: str = ""


class LoopDetector:
    """Loop detector to identify repetitive/runaway loops."""

    def __init__(self, limit: int = 3):
        self.limit = limit

    def check_for_loops(self, history: List[AgentAction]) -> None:
        """Checks history for consecutive loops of the same action.
        
        Raises RunawayLoopError if the same action (tool_name and parameters dict)
        is repeated consecutively >= limit times.
        """
        if self.limit <= 0:
            return

        if len(history) < self.limit:
            return

        if self.limit == 1:
            if history:
                raise RunawayLoopError(
                    f"Runaway loop detected: action '{history[0].tool_name}' repeated consecutively >= 1 times."
                )
            return

        consecutive_count = 1
        for i in range(1, len(history)):
            prev = history[i - 1]
            curr = history[i]
            if curr.tool_name == prev.tool_name and curr.parameters == prev.parameters:
                consecutive_count += 1
                if consecutive_count >= self.limit:
                    raise RunawayLoopError(
                        f"Runaway loop detected: action '{curr.tool_name}' with parameters {curr.parameters} "
                        f"was repeated {consecutive_count} times consecutively."
                    )
            else:
                consecutive_count = 1
