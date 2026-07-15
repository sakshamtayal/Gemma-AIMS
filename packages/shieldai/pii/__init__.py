"""ShieldAI PII detection and masking sub-package.

Deterministic regex-based PII scanning — no ML models, no NER.
"""

from packages.shieldai.pii.detector import PIIDetector
from packages.shieldai.pii.masker import mask_text
from packages.shieldai._types import PIIDetection

__all__ = ["PIIDetector", "PIIDetection", "mask_text"]
