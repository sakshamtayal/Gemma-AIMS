"""Deterministic regex-based PII detector.

Scans text with compiled Indian PII patterns and returns a list of
PIIDetection matches. No ML, no NER — pure regex, fully deterministic.
"""

import re
from typing import Iterator

from packages.shieldai._types import PIIDetection
from packages.shieldai.pii.patterns import PATTERN_MAP


class PIIDetector:
    """Scan text for Indian PII using compiled regex patterns.

    Deterministic: same text always produces the same list of detections
    in the same order (left-to-right, then by category within a position).
    """

    def detect(self, text: str) -> list[PIIDetection]:
        """Scan *text* and return every PII match found.

        Args:
            text: The raw text to scan.

        Returns:
            A list of ``PIIDetection`` objects, each specifying the
            category, matched value, and character offsets.  The list is
            sorted by ``start_char`` (left-to-right).  Results are always
            a list (not a generator) for deterministic iteration.
        """
        if not text:
            return []

        detections: list[PIIDetection] = []

        for category, patterns in PATTERN_MAP.items():
            for pattern in patterns:
                for match in pattern.finditer(text):
                    detections.append(
                        PIIDetection(
                            category=category,
                            value=match.group(),
                            start_char=match.start(),
                            end_char=match.end(),
                        )
                    )

        # Sort left-to-right so consumers get a consistent ordering.
        detections.sort(key=lambda d: (d.start_char, d.end_char))
        return detections
