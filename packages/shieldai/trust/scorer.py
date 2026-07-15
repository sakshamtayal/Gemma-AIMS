"""Trust score calculator — deterministic weighted formula.

Weights (from docs/SHIELDAI.md):
  citation  0.25
  grounding 0.30
  hallucination 0.20
  PII       0.10
  disclaimer 0.05
  consistency 0.10

All components are scored 0.0–1.0. Overall = weighted sum.
"""

from typing import Dict, List, Tuple
from packages.shieldai._types import TrustScore, GroundingResult, CitationResult
from packages.domain import RiskLevel
from packages.shieldai.errors import UnsupportedClaimError


WEIGHTS = {
    "citation": 0.25,
    "grounding": 0.30,
    "hallucination": 0.20,
    "pii": 0.10,
    "disclaimer": 0.05,
    "consistency": 0.10,
}


def _citation_score(results: Tuple[CitationResult, ...]) -> float:
    if not results:
        return 1.0  # No citations to check — neutral
    ok = sum(1 for r in results if r.exists and r.integrity_ok)
    return ok / len(results)


def _grounding_score(results: Tuple[GroundingResult, ...]) -> float:
    if not results:
        return 1.0
    supported = sum(1 for r in results if r.supported)
    return supported / len(results)


def _hallucination_score(unsupported_claims: int, total_claims: int) -> float:
    if total_claims == 0:
        return 1.0
    return 1.0 - (unsupported_claims / total_claims)


def _pii_score(detections: int) -> float:
    if detections == 0:
        return 1.0
    return max(0.0, 1.0 - (detections * 0.2))


def _disclaimer_score(present: bool) -> float:
    return 1.0 if present else 0.0


def _consistency_score(total_claims: int) -> float:
    # Simple heuristic: more claims = higher risk of inconsistency
    if total_claims <= 3:
        return 1.0
    elif total_claims <= 6:
        return 0.8
    return 0.6


def _risk_level(overall: float) -> RiskLevel:
    if overall >= 0.9:
        return RiskLevel.ROUTINE
    elif overall >= 0.7:
        return RiskLevel.SENSITIVE
    elif overall >= 0.5:
        return RiskLevel.HIGH
    return RiskLevel.EMERGENCY


class TrustScorer:
    """Weighted trust score calculator — no ML, no randomness."""

    def calculate(
        self,
        citation_results: Tuple[CitationResult, ...] = (),
        grounding_results: Tuple[GroundingResult, ...] = (),
        pii_detections: int = 0,
        disclaimer_present: bool = False,
        total_claims: int = 0,
    ) -> TrustScore:
        """Calculate weighted trust score across all dimensions.

        Args:
            citation_results: Results from CitationVerifier
            grounding_results: Results from GroundingChecker
            pii_detections: Count of PII instances found (0 = clean)
            disclaimer_present: Whether output contains a legal disclaimer
            total_claims: Total number of claims in the output

        Returns:
            TrustScore with overall score, per-dimension breakdown,
            warnings, and risk level.
        """
        unsupported = sum(1 for g in grounding_results if not g.supported)

        dims = {
            "citation": _citation_score(citation_results),
            "grounding": _grounding_score(grounding_results),
            "hallucination": _hallucination_score(unsupported, total_claims),
            "pii": _pii_score(pii_detections),
            "disclaimer": _disclaimer_score(disclaimer_present),
            "consistency": _consistency_score(total_claims),
        }

        overall = sum(dims[k] * WEIGHTS[k] for k in WEIGHTS)

        warnings = []
        if dims["citation"] < 0.5:
            warnings.append(f"Citation coverage low ({dims['citation']:.0%})")
        if dims["grounding"] < 0.5:
            warnings.append(f"Claim grounding low ({dims['grounding']:.0%})")
        if dims["hallucination"] < 0.8:
            warnings.append(f"Potential unsupported claims detected")
        if dims["pii"] < 1.0:
            warnings.append("PII detected in output")
        if not disclaimer_present:
            warnings.append("Legal disclaimer missing from output")

        return TrustScore(
            overall=round(overall, 4),
            dimensions=dims,
            warnings=tuple(warnings),
            risk_level=_risk_level(overall),
        )
