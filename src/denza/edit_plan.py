"""Transcript-derived edit suggestions for authorized footage; suggestions only."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class Edit:
    kind: str
    start: float
    end: float
    reason: str


def build_edit_plan(words: Iterable[dict], *, media_duration: float,
                    filler_words: Iterable[str] = ("um", "uh", "erm", "like", "matlab", "umm"),
                    silence_threshold: float = 0.8, padding: float = 0.12) -> list[Edit]:
    """Suggest silence/filler trims from word timestamps. Never modifies media."""
    if media_duration <= 0 or silence_threshold < 0 or padding < 0:
        raise ValueError("Invalid duration or edit thresholds")
    rows = []
    for row in words:
        text = str(row.get("text", "")).strip()
        start, end = float(row.get("start", -1)), float(row.get("end", -1))
        if text and 0 <= start < end <= media_duration:
            rows.append((text, start, end))
    rows.sort(key=lambda item: item[1])
    edits: list[Edit] = []
    filler = {str(w).strip().lower() for w in filler_words}
    previous_end = 0.0
    for text, start, end in rows:
        gap = start - previous_end
        if gap >= silence_threshold:
            left, right = previous_end + padding, start - padding
            if right > left:
                edits.append(Edit("silence", round(left, 3), round(right, 3), "long pause between transcript words"))
        if text.lower().strip(".,!?;:") in filler:
            edits.append(Edit("filler", round(max(0, start-padding), 3),
                              round(min(media_duration, end+padding), 3), "configured filler word"))
        previous_end = max(previous_end, end)
    edits.sort(key=lambda edit: (edit.start, edit.end))
    return edits
