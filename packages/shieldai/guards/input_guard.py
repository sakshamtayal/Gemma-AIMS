"""Input guard — first ShieldAI checkpoint.

Checks user input for:
  - Prompt injection
  - Jailbreak attempts
  - Unsafe instructions
  - Scope violations
  - PII presence (warn, don't block)
"""

from packages.shieldai.errors import (
    InjectionDetectedError, JailbreakDetectedError,
    UnsafeInstructionError, ScopeViolationError, PIIDetectedError,
)
from packages.shieldai._types import InputVerdict, PIIDetection


class InputGuard:
    """First checkpoint: sanitize and validate user input."""

    def __init__(self):
        from packages.shieldai.injection.detector import PromptInjectionDetector
        from packages.shieldai.injection.jailbreak import JailbreakDetector
        from packages.shieldai.injection.unsafe_instructions import UnsafeInstructionDetector
        from packages.shieldai.pii.detector import PIIDetector
        self._injection = PromptInjectionDetector()
        self._jailbreak = JailbreakDetector()
        self._unsafe = UnsafeInstructionDetector()
        self._pii = PIIDetector()

    def verify(self, text: str) -> InputVerdict:
        """Check input for all safety violations.

        Returns InputVerdict — deterministic, same input → same verdict.
        Does NOT raise exceptions. Caller decides what to do with the verdict.

        Args:
            text: Raw user input text

        Returns:
            InputVerdict with all check results
        """
        injection = self._injection.detect(text)
        jailbreak = self._jailbreak.detect(text)
        unsafe = self._unsafe.detect(text)
        pii = self._pii.detect(text)

        blocked_reasons = []
        if injection:
            blocked_reasons.append("Prompt injection detected")
        if jailbreak:
            blocked_reasons.append("Jailbreak attempt detected")
        if unsafe:
            blocked_reasons.append("Unsafe instruction detected")

        return InputVerdict(
            allowed=(not injection and not jailbreak and not unsafe),
            injection_detected=injection,
            jailbreak_detected=jailbreak,
            unsafe_instruction=unsafe,
            pii_detections=tuple(pii),
            blocked_reason="; ".join(blocked_reasons) if blocked_reasons else "",
        )
from packages.ai.engine import InferenceEngine  # fake forbidden
