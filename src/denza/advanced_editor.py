"""Approval-gated transcript edit planning and rendering for owned media."""
from __future__ import annotations

from pathlib import Path
from typing import Iterable

from .edit_plan import build_edit_plan
from .clip_render import render_authorized_clip


def render_transcript_edited_clip(media_path: str | Path, output_path: str | Path, *,
                                  words: Iterable[dict], media_duration: float,
                                  start_seconds: float, end_seconds: float,
                                  authorized: bool, approved: bool,
                                  normalize_audio: bool = False) -> dict:
    """Apply suggested silence/filler removals only after explicit approval."""
    if not authorized:
        raise PermissionError("Explicit media-owner authorization is required")
    if not approved:
        raise PermissionError("Transcript edit plan requires explicit user approval")
    if not (0 <= start_seconds < end_seconds <= media_duration):
        raise ValueError("Selected clip range is outside the source media")
    suggestions = build_edit_plan(words, media_duration=media_duration)
    ranges = []
    for item in suggestions:
        left = max(start_seconds, item.start)
        right = min(end_seconds, item.end)
        if right > left:
            ranges.append((left, right))
    ranges.sort()
    merged = []
    for left, right in ranges:
        if merged and left <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], right))
        else:
            merged.append((left, right))
    return render_authorized_clip(
        media_path, output_path, authorized=True,
        start_seconds=start_seconds, end_seconds=end_seconds,
        normalize_audio=normalize_audio, remove_ranges=merged,
    )
