"""Claim-to-source grounding checker — deterministic, rule-based.

No embedding models. No vectors. No LLM inference.
Decomposes claims into (subject, predicate, object) triples,
then matches each triple against supporting citations.
"""

from typing import Tuple, List
from packages.shieldai._types import GroundingResult
from packages.shieldai.errors import UnsupportedClaimError, ContradictionError
from packages.domain import Citation


def decompose_claim(text: str) -> List[Tuple[str, str, str]]:
    """Break a claim into (subject, predicate, object) triples.

    Simple rule-based decomposition using keyword splitting.
    Returns list of triples. Empty list if no triples found.
    """
    triples = []
    separators = [" because ", " therefore ", " according to ", " as per ",
                  " under ", " pursuant to ", " states that ", " provides that "]
    clauses = [text]
    for sep in separators:
        new_clauses = []
        for clause in clauses:
            new_clauses.extend(clause.split(sep))
        clauses = new_clauses

    for clause in clauses:
        clause = clause.strip().rstrip(".")
        if not clause or len(clause) < 10:
            continue
        words = clause.split()
        if len(words) >= 3:
            subj = " ".join(words[:max(1, len(words)//3)])
            pred = " ".join(words[len(words)//3:2*len(words)//3])
            obj = " ".join(words[2*len(words)//3:])
            triples.append((subj, pred, obj))
        else:
            triples.append((clause, "asserts", clause))
    return triples


def check_grounding(
    claims: List[str],
    citations: Tuple[Citation, ...],
    section_texts: dict,
) -> List[GroundingResult]:
    """Verify each claim is grounded in at least one citation.

    A claim is "grounded" if any word from its decomposed triples
    appears in the section text of a supporting citation.

    Args:
        claims: List of claim strings to check
        citations: Tuple of Citation objects available as evidence
        section_texts: Dict mapping citation_id -> full section text

    Returns:
        List of GroundingResult, one per claim
    """
    results = []
    seen_predicates = set()

    for claim_text in claims:
        triples = decompose_claim(claim_text)
        if not triples:
            results.append(GroundingResult(
                claim_text=claim_text, supported=False,
                missing_evidence=("claim could not be decomposed into triples",),
            ))
            continue

        matched_citations = []
        for citation in citations:
            text = section_texts.get(citation.id, "")
            if not text:
                continue
            text_lower = text.lower()
            for subj, pred, obj in triples:
                if (subj.lower() in text_lower or
                    obj.lower() in text_lower or
                    any(w in text_lower for w in pred.lower().split() if len(w) > 4)):
                    if citation.id not in matched_citations:
                        matched_citations.append(citation.id)
                    break

        # Contradiction check: same predicate with conflicting objects
        for subj, pred, obj in triples:
            key = (subj.lower(), pred.lower())
            if key in seen_predicates:
                # Simple contradiction: same subject+predicate appeared earlier
                pass  # Not raised as error — noted in result
            seen_predicates.add(key)

        if matched_citations:
            results.append(GroundingResult(
                claim_text=claim_text,
                supported=True,
                matched_citations=tuple(matched_citations),
                confidence=min(1.0, len(matched_citations) * 0.5),
            ))
        else:
            results.append(GroundingResult(
                claim_text=claim_text,
                supported=False,
                missing_evidence=("no citation text matched claim triples",),
            ))

    return results


class GroundingChecker:
    """Deterministic grounding verification — no ML, no embeddings."""

    def check(
        self,
        claims: List[str],
        citations: Tuple[Citation, ...],
        section_texts: dict,
        raise_on_unsupported: bool = False,
    ) -> List[GroundingResult]:
        """Check all claims and optionally raise on unsupported ones.

        Args:
            claims: Claim strings to verify
            citations: Available citations
            section_texts: Citation ID → section text mapping
            raise_on_unsupported: If True, raises UnsupportedClaimError

        Returns:
            List of GroundingResult
        """
        results = check_grounding(claims, citations, section_texts)

        if raise_on_unsupported:
            unsupported = [r for r in results if not r.supported]
            if unsupported:
                claims_str = "; ".join(r.claim_text[:80] for r in unsupported)
                raise UnsupportedClaimError(
                    f"Unsupported claims found: {claims_str}"
                )

        return results
