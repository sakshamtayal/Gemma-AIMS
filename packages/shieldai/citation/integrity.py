"""Citation integrity checks: jurisdiction, format, effective-period.

Deterministic — same citation + same jurisdiction always produces the same result.
No HTTP, no ML, no external libraries. Uses only domain objects and shieldai errors.
"""

import re
from datetime import datetime, timezone
from typing import NamedTuple, Optional

from packages.domain import Citation, Jurisdiction
from packages.shieldai.errors import CitationIntegrityError


class CitationIntegrityResult(NamedTuple):
    """Result of integrity checks on a single citation.

    Attributes:
        valid: True if all checks passed.
        jurisdiction_match: True if section format matches the expected jurisdiction.
        format_valid: True if section field contains a legal-section format.
        effective: True if not expired (or no effective_period metadata present).
        errors: Diagnostic strings explaining failures.
    """
    valid: bool
    jurisdiction_match: bool
    format_valid: bool
    effective: bool
    errors: tuple[str, ...]


# ── Jurisdiction-to-pattern mapping ──────────────────────────────────────

# Each jurisdiction has known section-format patterns that appear in
# authority section strings.  These are the codes a section string should
# contain for that jurisdiction.  IN (federal) is the broadest.
_JURISDICTION_SECTION_PATTERNS: dict[Jurisdiction, tuple[str, ...]] = {
    Jurisdiction.IN:    ("IN",),
    Jurisdiction.IN_DL: ("IN-DL", "DL"),
    Jurisdiction.IN_MH: ("IN-MH", "MH"),
    Jurisdiction.IN_KA: ("IN-KA", "KA"),
    Jurisdiction.IN_TN: ("IN-TN", "TN"),
    Jurisdiction.IN_WB: ("IN-WB", "WB"),
    Jurisdiction.IN_GJ: ("IN-GJ", "GJ"),
    Jurisdiction.IN_UP: ("IN-UP", "UP"),
    Jurisdiction.IN_RJ: ("IN-RJ", "RJ"),
}


# Recognised legal-section formats (article, section, schedule, rule, order).
_SECTION_FORMAT_RE = re.compile(
    r"(?:Section|S\.|s\.|Art\.|Article|Sch\.|Schedule|Rule|Order)\s+\d+[A-Za-z]*(?:\(\d+\))?",
    re.IGNORECASE,
)


def _check_effective_period(citation: Citation) -> tuple[bool, tuple[str, ...]]:
    """Check effective-period metadata on the anchor if present.

    The AuthorityAnchor dataclass does not currently carry effective_period
    fields.  This function uses hasattr/getattr so it works when those
    optional fields are added later without breaking the checker.
    """
    anchor = citation.anchor
    start: Optional[datetime] = None
    end: Optional[datetime] = None

    if hasattr(anchor, "effective_period_start"):
        start = getattr(anchor, "effective_period_start", None)
    if hasattr(anchor, "effective_period_end"):
        end = getattr(anchor, "effective_period_end", None)

    if start is None and end is None:
        # No effective-period metadata — assume valid.
        return True, ()

    now = datetime.now(timezone.utc)
    errors: list[str] = []

    if start is not None and now < start:
        errors.append("Citation not yet effective — start date is in the future")
    if end is not None and now >= end:
        errors.append("Citation has expired")

    return len(errors) == 0, tuple(errors)


class CitationIntegrityChecker:
    """Stateless integrity checks for legal citations.

    Verifies:
      - Jurisdiction: section format contains expected jurisdiction codes.
      - Format: section field matches a recognised legal-section pattern.
      - Effective period: anchor metadata (if present).
    """

    @staticmethod
    def check(citation: Citation, jurisdiction: Jurisdiction) -> CitationIntegrityResult:
        """Run all integrity checks and return a structured result.

        Args:
            citation: The Citation domain entity to validate.
            jurisdiction: The expected jurisdiction.

        Returns:
            CitationIntegrityResult with per-dimension flags and error messages.
            Callers decide whether to raise CitationIntegrityError.
        """
        section = citation.anchor.section
        errors: list[str] = []

        # ── Jurisdiction check ───────────────────────────────────────────
        jurisdiction_match = _check_jurisdiction(section, jurisdiction)
        if not jurisdiction_match:
            errors.append(
                f"Section '{section}' does not match "
                f"jurisdiction {jurisdiction.value}"
            )

        # ── Format check ─────────────────────────────────────────────────
        format_valid = bool(section.strip()) and bool(
            _SECTION_FORMAT_RE.search(section)
        )
        if not format_valid:
            errors.append(f"Section '{section}' is not a recognised legal format")

        # ── Effective-period check ───────────────────────────────────────
        effective, period_errors = _check_effective_period(citation)
        errors.extend(period_errors)

        valid = jurisdiction_match and format_valid and effective

        return CitationIntegrityResult(
            valid=valid,
            jurisdiction_match=jurisdiction_match,
            format_valid=format_valid,
            effective=effective,
            errors=tuple(errors),
        )


def _check_jurisdiction(section: str, jurisdiction: Jurisdiction) -> bool:
    """True when *any* of the jurisdiction's known patterns appear in the section."""
    patterns = _JURISDICTION_SECTION_PATTERNS.get(jurisdiction, ())
    if not patterns:
        # Unknown jurisdiction — be permissive.
        return True
    return any(pattern in section for pattern in patterns)
