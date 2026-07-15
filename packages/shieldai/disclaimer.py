"""Disclaimer enforcement — deterministic check for legal disclaimer presence."""

DISCLAIMER_PATTERNS = [
    "this is not legal advice",
    "does not constitute legal advice",
    "not a substitute for professional legal advice",
    "consult a qualified legal professional",
    "consult a lawyer",
    "consult an attorney",
    "for informational purposes only",
    "bar council of india",
    "legal information, not legal advice",
]


def has_disclaimer(text: str) -> bool:
    """Check if text contains a legal disclaimer.

    Case-insensitive substring match against known disclaimer patterns.
    Returns True if at least one pattern is found.
    """
    lower = text.lower()
    return any(pattern in lower for pattern in DISCLAIMER_PATTERNS)


def enforce_disclaimer(text: str) -> str:
    """Ensure text contains a disclaimer. Appends one if missing.

    Does NOT modify text that already has a disclaimer.
    """
    if has_disclaimer(text):
        return text
    return (text + "\n\n---\n*Disclaimer: This is not legal advice. "
            "For authoritative guidance, consult a qualified legal "
            "professional registered with the Bar Council of India.*")
