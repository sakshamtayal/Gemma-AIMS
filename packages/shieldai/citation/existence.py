"""Citation existence verification against the legal corpus.

Uses the CorpusRepository protocol (NOT the concrete SQLiteCorpusRepository)
so any compliant read-only corpus backend works. Only citation/existence.py
may import from packages/database.
"""

from typing import Optional

from packages.database.interfaces import CorpusRepository  # protocol — allowed
from packages.domain import Citation
from packages.shieldai.errors import CitationNotFoundError


class CitationExistenceChecker:
    """Verify that a Citation's statute reference exists in the corpus."""

    def __init__(self, corpus: CorpusRepository) -> None:
        self._corpus = corpus

    def check(self, citation: Citation) -> bool:
        """Return True if the statute referenced by the citation exists.

        Uses corpus.section_exists(statute_id) to verify existence.
        The statute_id is drawn from citation.anchor.version_id.

        Raises CitationNotFoundError if the section is not found.
        """
        statute_id = citation.anchor.version_id
        if not self._corpus.section_exists(statute_id):
            raise CitationNotFoundError(
                f"Statute '{statute_id}' not found in corpus "
                f"(citation: {citation.id})"
            )
        return True

    def get_text(self, citation: Citation) -> Optional[str]:
        """Return the full section text for the cited statute or None."""
        statute_id = citation.anchor.version_id
        return self._corpus.get_section_text(statute_id)
