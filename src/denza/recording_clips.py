"""Clip completed live-stream recordings supplied as authorized local files.

This is an ingestion boundary, not a live-stream recorder: it never connects to
platforms, captures streams, downloads URLs, or bypasses account permissions.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Mapping, Any

from .clip_workflow import ClipDraftBatch, create_clip_drafts
from .clipper import SemanticJudge
from .transcription import Transcriber


@dataclass(frozen=True)
class RecordingMetadata:
    recording_id: str
    owner_account_id: str
    status: str
    media_path: str
    authorized: bool


def create_recording_clip_drafts(
    recording: RecordingMetadata,
    *,
    selected_account_id: str,
    transcriber: Transcriber | None,
    provider_name: str,
    language: str = "und",
    media_duration: float | None = None,
    target_terms: Iterable[str] = (),
    semantic_judge: SemanticJudge | None = None,
    min_duration: float = 15.0,
    max_duration: float = 60.0,
    limit: int = 10,
) -> ClipDraftBatch:
    """Create approval-only clip drafts from a completed, authorized recording."""
    if not isinstance(recording, RecordingMetadata):
        raise ValueError("Recording metadata is required")
    if not isinstance(recording.recording_id, str) or not recording.recording_id.strip():
        raise ValueError("A recording ID is required")
    if not isinstance(selected_account_id, str) or not selected_account_id.strip():
        raise PermissionError("A selected connected account is required")
    if recording.owner_account_id != selected_account_id:
        raise PermissionError("Recording belongs to a different account")
    if recording.authorized is not True:
        raise PermissionError("Explicit recording-owner authorization is required")
    if recording.status != "completed":
        raise ValueError("Only completed recordings can be clipped")
    if not isinstance(recording.media_path, str) or not recording.media_path.strip():
        raise ValueError("A local recording path is required")
    path = Path(recording.media_path).expanduser()
    if not path.is_file():
        raise FileNotFoundError("Completed local recording was not found")

    return create_clip_drafts(
        path,
        authorized=True,
        transcriber=transcriber,
        provider_name=provider_name,
        language=language,
        media_duration=media_duration,
        target_terms=target_terms,
        semantic_judge=semantic_judge,
        min_duration=min_duration,
        max_duration=max_duration,
        limit=limit,
    )
