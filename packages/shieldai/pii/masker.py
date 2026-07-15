"""PII masking utility.

Replaces detected PII values with category labels while preserving
character offsets. Deterministic — no randomness, no hashing.
"""

from packages.shieldai._types import PIIDetection


def mask_text(text: str, detections: list[PIIDetection]) -> str:
    """Replace each detected PII span in *text* with its category label.

    The replacement label uses the format ``[CATEGORY]`` (uppercase),
    e.g. ``[AADHAAR]``, ``[PAN]``, ``[MOBILE]``.

    Masks from highest ``end_char`` to lowest so that earlier offsets
    remain valid after later replacements have already been applied.

    Args:
        text: The original text containing PII.
        detections: A list of ``PIIDetection`` objects, typically from
            ``PIIDetector.detect()``.

    Returns:
        The text with all detected PII spans replaced by ``[LABEL]``.
    """
    if not detections:
        return text

    # Sort descending by end_char (then start_char) so replacements
    # don't invalidate offsets for earlier (leftward) spans.
    ordered = sorted(
        detections,
        key=lambda d: (d.end_char, d.start_char),
        reverse=True,
    )

    chars: list[str] = list(text)

    for det in ordered:
        label = f"[{det.category.upper()}]"
        # Replace the span: splice in the label characters.
        chars[det.start_char : det.end_char] = label

    return "".join(chars)
