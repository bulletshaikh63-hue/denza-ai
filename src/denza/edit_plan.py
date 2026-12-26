"""Transcript-derived edit suggestions for authorized footage; suggestions only."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class Edit:
    kind: str
    start: float
    end: float
    reason: str


def _finite_number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def build_edit_plan(words: Iterable[dict], *, media_duration: float,
                    filler_words: Iterable[str] = ("um", "uh", "erm", "like", "matlab", "umm"),
                    silence_threshold: float = 0.8, padding: float = 0.12) -> list[Edit]:
    """Suggest silence/filler trims from word timestamps. Never modifies media.

    Only mapping rows with string text and finite numeric timestamps are used.
    Boolean values and numeric strings are rejected rather than coerced.
    """
    duration = _finite_number(media_duration)
    threshold = _finite_number(silence_threshold)
    pad = _finite_number(padding)
    if duration is None or threshold is None or pad is None:
        raise ValueError("Duration and edit thresholds must be finite numbers")
    if duration <= 0 or threshold < 0 or pad < 0:
        raise ValueError("Invalid duration or edit thresholds")

    rows = []
    for row in words:
        if not isinstance(row, dict):
            continue
        text = row.get("text")
        if not isinstance(text, str) or not text.strip():
            continue
        start = _finite_number(row.get("start"))
        end = _finite_number(row.get("end"))
        if start is not None and end is not None and 0 <= start < end <= duration:
            rows.append((text.strip(), start, end))
    rows.sort(key=lambda item: (item[1], item[2]))

    if isinstance(filler_words, (str, bytes)):
        raise ValueError("filler_words must be an iterable of strings")
    filler = set()
    for word in filler_words:
        if not isinstance(word, str):
            raise ValueError("filler_words entries must be strings")
        if word.strip():
            filler.add(word.strip().lower())

    edits: list[Edit] = []
    previous_end = 0.0
    for text, start, end in rows:
        gap = start - previous_end
        if gap >= threshold:
            left, right = previous_end + pad, start - pad
            if right > left:
                edits.append(Edit("silence", round(left, 3), round(right, 3),
                                  "long pause between transcript words"))
        if text.lower().strip(".,!?;:") in filler:
            edits.append(Edit("filler", round(max(0.0, start-pad), 3),
                              round(min(duration, end+pad), 3), "configured filler word"))
        previous_end = max(previous_end, end)
    return sorted(edits, key=lambda edit: (edit.start, edit.end, edit.kind))
