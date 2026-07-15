"""Trust report generator — produces a domain TrustReport from verification results."""

from datetime import datetime, timezone
from typing import Tuple

from packages.domain import TrustReport, RiskLevel
from packages.shieldai._types import TrustScore, CitationResult, GroundingResult


def generate_trust_report(
    score: TrustScore,
    citation_results: Tuple[CitationResult, ...] = (),
    grounding_results: Tuple[GroundingResult, ...] = (),
    report_id: str = "",
) -> TrustReport:
    """Generate a domain TrustReport from verification results.

    Args:
        score: TrustScore from TrustScorer.calculate()
        citation_results: Citation verification results
        grounding_results: Grounding check results
        report_id: Optional report identifier (auto-generated if empty)

    Returns:
        TrustReport domain object ready for persistence
    """
    import uuid

    if not report_id:
        report_id = f"tr-{uuid.uuid4().hex[:12]}"

    # Coverage: what was verified
    coverage = _build_coverage(citation_results, grounding_results)

    # Freshness: current time
    freshness = datetime.now(timezone.utc)

    # Fact completeness
    supported = sum(1 for g in grounding_results if g.supported)
    total = len(grounding_results)
    if total > 0:
        completeness = f"{supported}/{total} claims supported"
    else:
        completeness = "no claims verified"

    # Privacy
    privacy = "PII scan clean" if score.dimensions.get("pii", 1.0) >= 1.0 else "PII detected"

    # Limitations
    limitations = list(score.warnings)
    if not citation_results:
        limitations.append("No citation verification performed")
    if not grounding_results:
        limitations.append("No grounding verification performed")
    limitations.append(f"Score: citation={score.dimensions.get('citation',0):.0%}, "
                       f"grounding={score.dimensions.get('grounding',0):.0%}")

    return TrustReport(
        id=report_id,
        coverage=coverage,
        freshness=freshness,
        fact_completeness=completeness,
        privacy=privacy,
        risk=score.risk_level,
        limitations=tuple(limitations),
    )


def _build_coverage(
    citations: Tuple[CitationResult, ...],
    grounding: Tuple[GroundingResult, ...],
) -> str:
    parts = []
    if citations:
        ok = sum(1 for c in citations if c.exists and c.integrity_ok)
        parts.append(f"{ok}/{len(citations)} citations verified")
    if grounding:
        supported = sum(1 for g in grounding if g.supported)
        parts.append(f"{supported}/{len(grounding)} claims grounded")
    if not parts:
        return "No verification performed"
    return "; ".join(parts)
