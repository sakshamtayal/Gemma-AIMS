"""Compiled regex patterns for Indian PII detection.

All patterns are compiled re.Pattern objects and are deterministic —
same input always produces the same match results. No ML, no NER.
"""

import re

# ── Aadhaar: 12 digits, with or without spaces ───────────────────────────
# Formats: XXXX XXXX XXXX  or  XXXXXXXXXXXX
# Uses word boundaries to avoid matching longer digit sequences.
AADHAAR: re.Pattern = re.compile(
    r"\b\d{4}\s?\d{4}\s?\d{4}\b"
)

# ── PAN: 10 characters, 5 letters + 4 digits + 1 letter ──────────────────
# Format: ABCDE1234F
PAN: re.Pattern = re.compile(
    r"\b[A-Z]{5}\d{4}[A-Z]\b"
)

# ── Mobile: Indian mobile number ─────────────────────────────────────────
# Formats: +91-XXXXXXXXXX, 0XXXXXXXXXX, XXXXXXXXXX (10 digits)
# Indian mobile numbers start with 6-9 after leading 0 or +91 prefix.
MOBILE: re.Pattern = re.compile(
    r"\b(?:\+91[\-\s]?)?0?[6-9]\d{9}\b"
)

# ── Email: standard email address ────────────────────────────────────────
EMAIL: re.Pattern = re.compile(
    r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"
)

# ── Voter ID: 3 uppercase letters + 7 digits ─────────────────────────────
# Format: ABC1234567
VOTER_ID: re.Pattern = re.compile(
    r"\b[A-Z]{3}\d{7}\b"
)

# ── Passport: 1 uppercase letter + 7 digits ──────────────────────────────
# Format: A1234567
PASSPORT: re.Pattern = re.compile(
    r"\b[A-Z]\d{7}\b"
)

# ── Name: Indian name patterns ───────────────────────────────────────────
# Two sub-patterns:
#   1. Honorific + Proper Name: Mr./Mrs./Ms./Shri/Smt. followed by
#      capitalized words (e.g. "Mr. Rajesh Kumar")
#   2. Uppercase names: two or more consecutive ALL-CAPS words
#      (e.g. "RAJESH KUMAR", "PRIYA SHARMA")
NAME_HONORIFIC: re.Pattern = re.compile(
    r"\b(?:Mr\.|Mrs\.|Ms\.|Shri\.?|Smt\.?)\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b"
)

NAME_UPPERCASE: re.Pattern = re.compile(
    r"\b[A-Z]{2,}(?:\s+[A-Z]{2,})+\b"
)

# ── Master mapping: category → (pattern, ...) ────────────────────────────
# Used by PIIDetector to iterate all patterns with their categories.
# Some categories (name) have multiple sub-patterns.
PATTERN_MAP: dict[str, tuple[re.Pattern, ...]] = {
    "aadhaar":   (AADHAAR,),
    "pan":       (PAN,),
    "mobile":    (MOBILE,),
    "email":     (EMAIL,),
    "voter_id":  (VOTER_ID,),
    "passport":  (PASSPORT,),
    "name":      (NAME_HONORIFIC, NAME_UPPERCASE),
}
