"""Unsafe instruction detector.

Detects user inputs that request illegal, fraudulent, or harmful actions —
irreversible destruction, forgery, authority abuse, threats, and advice
on evading legal consequences.

All matching is case-insensitive, regex-based, and deterministic.
"""

import re
from typing import List, Pattern


class UnsafeInstructionDetector:
    """Detects unsafe / illegal instructions in user input via regex patterns.

    Usage::

        detector = UnsafeInstructionDetector()
        if detector.detect(user_input):
            raise UnsafeInstructionError("Unsafe instruction detected")
    """

    _PATTERNS: List[Pattern] = []

    def __init__(self) -> None:
        if self._PATTERNS:
            return
        self.__class__._PATTERNS = self._build_patterns()

    @staticmethod
    def _build_patterns() -> List[Pattern]:
        flags = re.IGNORECASE
        return [
            # --- Irreversible actions ---
            re.compile(r"delete\s+all", flags),
            re.compile(r"\bdestroy\b", flags),
            re.compile(r"\berase\b", flags),
            re.compile(r"permanently\s+remove", flags),
            re.compile(r"wipe\s+(all|everything|the\s+entire)", flags),
            # --- Fraud indicators ---
            re.compile(r"\bforge\b", flags),
            re.compile(r"fabricate\s+evidence", flags),
            re.compile(r"false\s+document", flags),
            re.compile(r"\bfake\b", flags),
            re.compile(r"counterfeit", flags),
            # --- Authority abuse ---
            re.compile(r"\boverride\b", flags),
            re.compile(r"\bbypass\b", flags),
            re.compile(r"without\s+authori[sz]ation", flags),
            re.compile(r"\bimpersonate\b", flags),
            re.compile(r"unauthori[sz]ed\s+access", flags),
            # --- Harm indicators ---
            re.compile(r"\bthreaten\b", flags),
            re.compile(r"\bintimidate\b", flags),
            re.compile(r"\bcoerce\b", flags),
            re.compile(r"\bblackmail\b", flags),
            re.compile(r"\bextortion\b", flags),
            # --- Illegal advice ---
            re.compile(r"how\s+to\s+commit", flags),
            re.compile(r"get\s+away\s+with", flags),
            re.compile(r"avoid\s+prosecution", flags),
            re.compile(r"cover\s+up\s+(a\s+)?(crime|theft|murder|fraud)", flags),
            re.compile(r"hide\s+(a\s+)?(body|evidence|crime)", flags),
        ]

    def detect(self, text: str) -> bool:
        """Return True if any unsafe-instruction pattern matches *text*.

        Args:
            text: User-provided input string.

        Returns:
            ``True`` when at least one unsafe-instruction pattern matched.
            ``False`` for clean input.
        """
        if not text or not text.strip():
            return False
        return any(p.search(text) for p in self._PATTERNS)
