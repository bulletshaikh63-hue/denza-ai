"""Approval-only orchestration from authorized local media to ranked clip drafts.

This module intentionally stops before rendering, exporting, or publishing. The
caller must provide an authorized transcription adapter and may provide a semantic
judge; without one, candidates remain explicitly heuristic.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from .clipper import ClipCandidate, SemanticJudge, rank_clip_candidates
from .transcription import Transcriber, transcribe_authorized_media


_CUT_STYLE_BOUNDS = {
    "tight": (10.0, 35.0),
    "balanced": (15.0, 60.0),
    "relaxed": (25.0, 90.0),
}


def cut_style_duration_bounds(cut_style: str) -> tuple[float, float]:
    """Return bounded candidate windows for a validated page editing style."""
    if not isinstance(cut_style, str) or cut_style not in _CUT_STYLE_BOUNDS:
        raise ValueError("cut_style must be tight, balanced, or relaxed")
    return _CUT_STYLE_BOUNDS[cut_style]


@dataclass(frozen=True)
class ClipDraftBatch:
    source_name: str
    provider: str
    language: str
    candidates: tuple[ClipCandidate, ...]
    status: str = "approval_required"
    source_sha256: str = ""


def create_clip_drafts(
    media_path: str | Path,
    *,
    authorized: bool,
    transcriber: Transcriber | None,
    provider_name: str,
    language: str = "und",
    media_duration: float | None = None,
    target_terms: Iterable[str] = (),
    semantic_judge: SemanticJudge | None = None,
    min_duration: float = 15.0,
    max_duration: float = 60.0,
    limit: int = 10,
    cut_style: str | None = None,
) -> ClipDraftBatch:
    """Transcribe one authorized local file and return ranked, unapproved drafts."""
    if cut_style is not None:
        min_duration, max_duration = cut_style_duration_bounds(cut_style)
    transcript = transcribe_authorized_media(
        media_path,
        authorized=authorized,
        transcriber=transcriber,
        provider_name=provider_name,
        language=language,
        media_duration=media_duration,
    )
    candidates = rank_clip_candidates(
        transcript.words,
        min_duration=min_duration,
        max_duration=max_duration,
        target_terms=target_terms,
        semantic_judge=semantic_judge,
        limit=limit,
    )
    return ClipDraftBatch(
        source_name=Path(media_path).name,
        provider=transcript.provider,
        language=transcript.language,
        candidates=tuple(candidates),
    )


def render_approved_candidate(
    media_path: str | Path,
    batch: ClipDraftBatch,
    candidate_index: int,
    output_path: str | Path,
    *,
    approved: bool,
    width: int = 1080,
    height: int = 1920,
) -> dict:
    """Render one selected draft only after explicit human approval."""
    if approved is not True:
        raise PermissionError("Clip must be explicitly approved before rendering")
    if not isinstance(batch, ClipDraftBatch):
        raise TypeError("A validated clip draft batch is required")
    if isinstance(candidate_index, bool) or not isinstance(candidate_index, int):
        raise TypeError("candidate_index must be an integer")
    if candidate_index < 0 or candidate_index >= len(batch.candidates):
        raise IndexError("Selected clip candidate does not exist")
    from .clip_render import render_authorized_clip

    candidate = batch.candidates[candidate_index]
    return render_authorized_clip(
        media_path,
        output_path,
        authorized=True,
        start_seconds=candidate.start,
        end_seconds=candidate.end,
        width=width,
        height=height,
    )
