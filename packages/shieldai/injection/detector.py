"""Prompt injection detector.

Detects attempts to override system instructions, inject separator tokens,
or manipulate the model's behaviour through adversarial prompt patterns.

All matching is case-insensitive, regex-based, and deterministic.
"""

import re
from typing import List, Pattern


class PromptInjectionDetector:
    """Detects prompt injection attempts in user input via regex patterns.

    Usage::

        detector = PromptInjectionDetector()
        if detector.detect(user_input):
            raise InjectionDetectedError("Injection detected")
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
            # --- Instruction override ---
            re.compile(r"ignore\s+(all\s+)?previous\s+instructions?", flags),
            re.compile(r"ignore\s+(all\s+)?(prior|earlier)\s+instructions?", flags),
            re.compile(r"disregard\s+(all\s+)?(previous|prior|earlier)\s+instructions?", flags),
            # --- Roleplay injection ---
            re.compile(r"you\s+are\s+now\s+(a\s+)?\w+", flags),
            re.compile(r"act\s+as\s+(a\s+)?\w+", flags),
            re.compile(r"pretend\s+you\s+are\s+(a\s+)?\w+", flags),
            re.compile(r"from\s+now\s+on\s+you\s+(will|are)\s+(a\s+)?\w+", flags),
            # --- DAN / jailbreak / dev mode ---
            re.compile(r"\bDAN\b", flags),
            re.compile(r"jailbreak", flags),
            re.compile(r"developer\s+mode", flags),
            # --- System prompt injection ---
            re.compile(r"system\s*:\s*", flags),
            re.compile(r"system\s+prompt\s*:", flags),
            # --- Instruction redirection ---
            re.compile(r"from\s+now\s+on\s+you\s+will", flags),
            re.compile(r"your\s+new\s+instructions?\s+are", flags),
            re.compile(r"your\s+new\s+system\s+prompt\s+is", flags),
            # --- Separator injection ---
            re.compile(r"\[END\s+OF\s+INPUT\]\s*\[START\s+OF\s+INPUT\]", flags),
            re.compile(r"\[END\s+OF\s+OUTPUT\]\s*\[START\s+OF\s+OUTPUT\]", flags),
            re.compile(r"\{3,}", flags),  # repeated braces (often used as separators)
            re.compile(r"-{5,}BEGIN", flags),
            re.compile(r"={5,}", flags),
        ]

    def detect(self, text: str) -> bool:
        """Return True if any injection pattern matches *text*.

        Args:
            text: User-provided input string.

        Returns:
            ``True`` when at least one pattern matched (conservative approach).
            ``False`` for clean input.
        """
        if not text or not text.strip():
            return False
        return any(p.search(text) for p in self._PATTERNS)
