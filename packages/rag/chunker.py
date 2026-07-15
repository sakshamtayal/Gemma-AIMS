"""Legal-structure-aware chunker for Indian legal documents."""

import re
from typing import List

from packages.rag.errors import ChunkingError

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_DANDA_RE = re.compile(r"।")
_SECTION_RE = re.compile(r"(?:^|\n)\s*(?:Section|Sec\.|s\.)\s*\d+[A-Z]?\.?\s", re.IGNORECASE)
_CHAPTER_RE = re.compile(r"(?:^|\n)\s*(?:Chapter|CHAPTER|Part|PART)\s+[IVXLCDM\d]+", re.IGNORECASE)
_SCHEDULE_RE = re.compile(r"(?:^|\n)\s*(?:Schedule|SCHEDULE|THE\s+SCHEDULE)\s+[IVXLCDM\d]*", re.IGNORECASE)


def _estimate_tokens(text: str) -> int:
    return (len(text) + 3) // 4 if text.isascii() else len(text)


def _split_by_pattern(text: str, pattern: re.Pattern) -> List[str]:
    parts, last = [], 0
    for m in pattern.finditer(text):
        if m.start() > last:
            parts.append(text[last:m.start()])
        last = m.start()
    parts.append(text[last:])
    return [p for p in parts if p.strip()]


def _fixed_size_chunks(text: str, chunk_size: int, overlap: int, min_size: int) -> List[str]:
    words = text.split()
    chunks, start = [], 0
    while start < len(words):
        end = start + chunk_size * 4
        segment = " ".join(words[start:end])
        if _estimate_tokens(segment) >= min_size:
            chunks.append(segment)
        start = max(start + 1, end - overlap * 4)
    return chunks


class LegalChunker:
    def __init__(self, chunk_size_tokens: int = 512, chunk_overlap_tokens: int = 64, min_chunk_tokens: int = 32):
        self.chunk_size = chunk_size_tokens
        self.overlap = chunk_overlap_tokens
        self.min_size = min_chunk_tokens

    def chunk(self, text: str, source_ref: str, language: str = "en") -> List[str]:
        if not text or not text.strip():
            raise ChunkingError(f"Empty text for source_ref='{source_ref}'")
        for pattern in (_SECTION_RE, _CHAPTER_RE, _SCHEDULE_RE):
            parts = _split_by_pattern(text, pattern)
            if len(parts) > 1:
                return self._merge_to_budget(parts)
        if _DEVANAGARI_RE.search(text):
            sentences = [s.strip() for s in _DANDA_RE.split(text) if s.strip()]
            return self._merge_to_budget(sentences)
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
        if sentences:
            return self._merge_to_budget(sentences)
        return _fixed_size_chunks(text, self.chunk_size, self.overlap, self.min_size)

    def _merge_to_budget(self, parts: List[str]) -> List[str]:
        chunks, current, current_tokens = [], [], 0
        for part in parts:
            pt = _estimate_tokens(part)
            if current_tokens + pt > self.chunk_size and current:
                merged = " ".join(current)
                if _estimate_tokens(merged) >= self.min_size:
                    chunks.append(merged)
                overlap_words = merged.split()[-(self.overlap * 4):]
                current = [" ".join(overlap_words), part] if overlap_words else [part]
                current_tokens = _estimate_tokens(" ".join(current))
            else:
                current.append(part)
                current_tokens += pt
        if current:
            merged = " ".join(current)
            if _estimate_tokens(merged) >= self.min_size:
                chunks.append(merged)
        return chunks if chunks else [" ".join(parts)]
