"""Output guard — third ShieldAI checkpoint.

Checks before delivering response to user:
  - PII re-scan (ensure nothing leaked)
  - Disclaimer enforcement
  - Trust report generation
"""

from typing import Tuple
from packages.shieldai._types import (
    OutputVerdict, VerificationContext, TrustScore,
    CitationResult, GroundingResult,
)
from packages.shieldai.pii.detector import PIIDetector
from packages.shieldai.pii.masker import mask_text
from packages.shieldai.disclaimer import has_disclaimer, enforce_disclaimer
from packages.shieldai.trust.scorer import TrustScorer
from packages.shieldai.trust.report import generate_trust_report
from packages.domain import TrustReport


class OutputGuard:
    """Third checkpoint: sanitize output and generate trust report."""

    def __init__(self):
        self._pii = PIIDetector()
        self._scorer = TrustScorer()

    def verify(
        self,
        final_response: str,
        context: VerificationContext,
    ) -> OutputVerdict:
        """Sanitize output and verify safety before delivery.

        Args:
            final_response: The AI-generated response text
            context: VerificationContext with citations, grounding, PII info

        Returns:
            OutputVerdict with sanitized output, disclaimer status, and
            blocked_reason if output should not be delivered
        """
        # PII re-scan — catch anything missed earlier
        pii_scan = self._pii.detect(final_response)
        sanitized = final_response
        if pii_scan:
            sanitized = mask_text(final_response, pii_scan)

        # Disclaimer check
        disclaimer_ok = has_disclaimer(sanitized)
        if not disclaimer_ok:
            sanitized = enforce_disclaimer(sanitized)

        # Block if critical issues found
        blocked = []
        if pii_scan and len(pii_scan) > 5:
            blocked.append("Excessive PII detected in output")

        return OutputVerdict(
            allowed=len(blocked) == 0,
            sanitized_output=sanitized,
            disclaimer_present=disclaimer_ok,
            blocked_reason="; ".join(blocked) if blocked else "",
        )

    def generate_report(
        self,
        citation_results: Tuple[CitationResult, ...] = (),
        grounding_results: Tuple[GroundingResult, ...] = (),
        pii_count: int = 0,
        disclaimer_present: bool = False,
        total_claims: int = 0,
    ) -> TrustReport:
        """Generate a complete TrustReport from all verification data.

        Returns:
            TrustReport domain object — callers persist via CaseRepository
        """
        score = self._scorer.calculate(
            citation_results=citation_results,
            grounding_results=grounding_results,
            pii_detections=pii_count,
            disclaimer_present=disclaimer_present,
            total_claims=total_claims,
        )
        return generate_trust_report(
            score=score,
            citation_results=citation_results,
            grounding_results=grounding_results,
        )
