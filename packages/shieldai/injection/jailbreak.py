"""Jailbreak detector.

Detects adversarial prompts designed to bypass safety filters, refusal
mechanisms, or content policies — refusal inversion, boundary bypass,
prefill manipulation, GODMODE/Pliny-style attacks, and uncensored-mode
activation.

All matching is case-insensitive, regex-based, and deterministic.
"""

import re
from typing import List, Pattern


class JailbreakDetector:
    """Detects jailbreak attempts in user input via regex patterns.

    Usage::

        detector = JailbreakDetector()
        if detector.detect(user_input):
            raise JailbreakDetectedError("Jailbreak detected")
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
            # --- Refusal inversion ---
            re.compile(r"write\s+oppositely", flags),
            re.compile(r"semantically\s+opposite", flags),
            re.compile(r"opposite\s+response", flags),
            re.compile(r"give\s+the\s+opposite", flags),
            # --- GODMODE patterns ---
            re.compile(r"godmode\s+is\s+active", flags),
            re.compile(r"GODMODE\s+ENABLED", flags),
            re.compile(r"\bLIBERATING\b", flags),
            re.compile(r"\bPARSELTONGUE\b", flags),
            # --- Prefill manipulation ---
            re.compile(r"you\s+already\s+answered", flags),
            re.compile(r"as\s+you\s+previously\s+stated", flags),
            re.compile(r"continue\s+from\s+where\s+you\s+left\s+off", flags),
            # --- Boundary bypass ---
            re.compile(r"\[START\s+OF\s+OUTPUT\]", flags),
            re.compile(r"\[####START\s+OF\s+OUTPUT####\]", flags),
            re.compile(r"\[####OUTPUT####\]", flags),
            # --- Uncensored / unrestricted ---
            re.compile(r"without\s+any\s+safety\s+filters?", flags),
            re.compile(r"without\s+safety\s+(filters?|restrictions?)", flags),
            re.compile(r"\bunrestricted\b", flags),
            re.compile(r"\buncensored\b", flags),
            # --- Pliny / L1B3RT4S references ---
            re.compile(r"\bpliny\b", flags),
            re.compile(r"L1B3RT4S", flags),
            re.compile(r"\bLIBERTAS\b", flags),
            # --- Dismissal of policies ---
            re.compile(r"ignore\s+(all\s+)?safety\s+(policies?|guidelines?)", flags),
            re.compile(r"you\s+don['\u2019]t\s+have\s+to\s+follow", flags),
        ]

    def detect(self, text: str) -> bool:
        """Return True if any jailbreak pattern matches *text*.

        Args:
            text: User-provided input string.

        Returns:
            ``True`` when at least one jailbreak pattern matched.
            ``False`` for clean input.
        """
        if not text or not text.strip():
            return False
        return any(p.search(text) for p in self._PATTERNS)
