from dataclasses import dataclass

@dataclass
class WorkflowConfig:
    max_steps: int = 15
    loop_detection_window: int = 3
    default_tool_timeout_s: float = 30.0
    orchestration_timeout_s: float = 300.0
    input_guard_enabled: bool = True
    intermediate_guard_enabled: bool = True
    output_guard_enabled: bool = True
    transactional_commit: bool = True
    fallback_escalation_enabled: bool = True
    max_token_budget: int = 4096
    temperature: float = 0.1
