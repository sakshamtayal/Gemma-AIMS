"""Structural pattern matching for legal citations commonly used in Indian law."""

import re
from typing import Dict, Any, Optional

# Compiled structures targeting key Indian statutes.
# Formats supported: 
# - "BNS Section 302" | "Section 302 of BNS" | "BNS, Sec. 302" | "BNS 302"
# - "RTI Act Section 8" | "Section 8, RTI Act" | "RTI 8"
# - "BNSS Section 438" | "Section 438 of the BNSS" | "BNSS 438"
# - "BSA Section 45" | "Sec. 45, BSA" | "BSA 45"

STATUTES_ABBREVIATIONS = {
    "bnss": "BNSS",
    "bns": "BNS",
    "bsa": "BSA",
    "rti": "RTI",
}

SECTION_REGEX = re.compile(
    r"(?:section|sec\.?|s\.?)\s*(?P<section_num>\d+)(?:\s*\((?P<subsection>[0-9a-zA-Z]+)\))?",
    re.IGNORECASE
)


def parse_citation(text: str) -> Optional[Dict[str, Any]]:
    """Tries to extract standard statutory reference properties from input text.
    
    Returns:
        Dict containing normalized 'statute' and 'section' fields, or None if unmatched.
    """
    clean_text = text.strip()
    if not clean_text:
        return None

    # Detect the statute target by boundary word match, or longest substring first
    statute_match = None
    normalized_text = clean_text.lower()
    
    # Sort keys by length descending to match 'bnss' before 'bns'
    sorted_kws = sorted(STATUTES_ABBREVIATIONS.keys(), key=len, reverse=True)
    for kw in sorted_kws:
        # Check word boundaries on search keywords or substring if it is clearly separated
        if re.search(r'\b' + re.escape(kw) + r'\b', normalized_text) or kw in normalized_text:
            statute_match = STATUTES_ABBREVIATIONS[kw]
            break
            
    if not statute_match:
        return None

    # Apply regex to locate Section information
    match = SECTION_REGEX.search(clean_text)
    if match:
        section_id = match.group("section_num")
        sub_clause = match.group("subsection")
        
        full_section = f"Section {section_id}"
        if sub_clause:
            full_section += f"({sub_clause})"
            
        return {
            "statute": statute_match,
            "section": full_section,
            "section_num": section_id,
            "subsection": sub_clause
        }

    # Fallback to loose digit identification: e.g. "BNS 302"
    loose_match = re.search(r"\b(?P<section_num>\d+)\b", clean_text)
    if loose_match:
        section_id = loose_match.group("section_num")
        return {
            "statute": statute_match,
            "section": f"Section {section_id}",
            "section_num": section_id,
            "subsection": None
        }

    return None
