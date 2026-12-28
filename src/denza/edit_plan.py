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


def build_edit_plan(words: Iterable[dict], *, media_duration: float,
                    filler_words: Iterable[str] = ("um", "uh", "erm", "like", "matlab", "umm"),
                    silence_threshold: float = 0.8, padding: float = 0.12) -> list[Edit]:
    """Suggest silence/filler trims from word timestamps. Never modifies media.

    Malformed transcript rows are ignored. Overlapping word timestamps are
    tolerated; pause suggestions are calculated against the furthest prior end.
    """
    try:
        duration = float(media_duration)
        threshold = float(silence_threshold)
        pad = float(padding)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Invalid duration or edit thresholds") from exc
    if not all(math.isfinite(v) for v in (duration, threshold, pad)):
        raise ValueError("Duration and edit thresholds must be finite")
    if duration <= 0 or threshold < 0 or pad < 0:
        raise ValueError("Invalid duration or edit thresholds")

    rows = []
    for row in words:
        if not isinstance(row, dict):
            continue
        text = str(row.get("text", "")).strip()
        try:
            start = float(row.get("start", -1))
            end = float(row.get("end", -1))
        except (TypeError, ValueError, OverflowError):
            continue
        if text and math.isfinite(start) and math.isfinite(end) and 0 <= start < end <= duration:
            rows.append((text, start, end))
    rows.sort(key=lambda item: (item[1], item[2]))

    edits: list[Edit] = []
    filler = {str(w).strip().lower() for w in filler_words if str(w).strip()}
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
