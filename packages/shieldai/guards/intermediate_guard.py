"""Intermediate guard — second ShieldAI checkpoint.

Checks after tool execution / retrieval:
  - Citation existence and integrity
  - Claim grounding in retrieved sources

Does NOT fetch sources — receives them from caller (Workflow).
"""

from typing import Tuple, Dict, List

from packages.domain import Citation
from packages.domain.value_objects import Jurisdiction
from packages.shieldai._types import IntermediateVerdict, CitationResult, GroundingResult
from packages.shieldai.citation.existence import CitationExistenceChecker
from packages.shieldai.citation.integrity import CitationIntegrityChecker
from packages.shieldai.citation.verifier import CitationVerifier
from packages.shieldai.grounding.checker import GroundingChecker


class IntermediateGuard:
    """Second checkpoint: validate citations and grounding."""

    def __init__(self, existence_checker: CitationExistenceChecker):
        integrity = CitationIntegrityChecker()
        self._citation_verifier = CitationVerifier(existence_checker, integrity)
        self._grounding = GroundingChecker()

    def verify(
        self,
        citations: Tuple[Citation, ...],
        claims: List[str],
        section_texts: Dict[str, str],
        jurisdiction: Jurisdiction = Jurisdiction.IN,
    ) -> IntermediateVerdict:
        """Verify citations and grounding for retrieved/processed content.

        Args:
            citations: Citation objects to verify
            claims: Claim strings extracted from AI output
            section_texts: Citation ID → full section text mapping
            jurisdiction: Expected jurisdiction for integrity checks

        Returns:
            IntermediateVerdict with all verification results
        """
        # Citation verification
        citation_results = []
        for cit in citations:
            try:
                result = self._citation_verifier.verify(cit, jurisdiction)
                citation_results.append(result)
            except Exception:
                citation_results.append(CitationResult(
                    citation_id=cit.id, exists=False, integrity_ok=False,
                    jurisdiction_match=False, effective_period_valid=False,
                    errors=("verification failed",),
                ))

        # Grounding check
        grounding_results = self._grounding.check(
            claims=claims,
            citations=citations,
            section_texts=section_texts,
            raise_on_unsupported=False,
        )

        # Determine if allowed
        all_citations_ok = all(
            r.exists and r.integrity_ok for r in citation_results
        ) if citation_results else True
        all_grounded = all(
            g.supported for g in grounding_results
        ) if grounding_results else True

        blocked = []
        if not all_citations_ok:
            blocked.append("One or more citations failed verification")
        if not all_grounded:
            blocked.append("One or more claims are not grounded")

        return IntermediateVerdict(
            allowed=all_citations_ok and all_grounded,
            citation_results=tuple(citation_results),
            grounding_results=tuple(grounding_results),
            blocked_reason="; ".join(blocked) if blocked else "",
        )
