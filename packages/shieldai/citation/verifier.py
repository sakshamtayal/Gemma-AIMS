"""CitationVerifier — orchestrates existence and integrity checks.

Aggregates results from CitationExistenceChecker and CitationIntegrityChecker
into a single CitationResult (from packages.shieldai._types).
"""

from packages.domain import Citation, Jurisdiction
from packages.shieldai._types import CitationResult
from packages.shieldai.citation.existence import CitationExistenceChecker
from packages.shieldai.citation.integrity import CitationIntegrityChecker
from packages.shieldai.errors import CitationNotFoundError


class CitationVerifier:
    """Orchestrator that runs existence then integrity checks.

    Existence is checked first — if the citation does not exist in the corpus,
    integrity checks are skipped (the result is meaningless without existence).
    """

    def __init__(
        self,
        existence: CitationExistenceChecker,
        integrity: CitationIntegrityChecker,
    ) -> None:
        self._existence = existence
        self._integrity = integrity

    def verify(self, citation: Citation, jurisdiction: Jurisdiction) -> CitationResult:
        """Run existence + integrity checks and aggregate into a CitationResult.

        Flow:
          1. existence.check() — if the statute does not exist, return
             CitationResult with exists=False and skip integrity.
          2. integrity.check() — run jurisdiction, format, and effective-period
             checks.
          3. Aggregate into a single CitationResult.

        Returns:
            CitationResult with all fields populated.
        """
        # ── Step 1: Existence ────────────────────────────────────────────
        try:
            self._existence.check(citation)
            exists = True
        except CitationNotFoundError:
            return CitationResult(
                citation_id=citation.id,
                exists=False,
                integrity_ok=False,
                jurisdiction_match=False,
                effective_period_valid=False,
                errors=("Citation not found in corpus",),
            )

        # ── Step 2: Integrity ────────────────────────────────────────────
        result = self._integrity.check(citation, jurisdiction)

        return CitationResult(
            citation_id=citation.id,
            exists=True,
            integrity_ok=result.valid,
            jurisdiction_match=result.jurisdiction_match,
            effective_period_valid=result.effective,
            errors=result.errors,
        )
