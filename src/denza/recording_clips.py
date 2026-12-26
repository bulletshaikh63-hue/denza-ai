"""Clip completed live-stream recordings supplied as authorized local files.

This is an ingestion boundary, not a live-stream recorder: it never connects to
platforms, captures streams, downloads URLs, or bypasses account permissions.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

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


def _required_text(value: object, field: str, *, max_length: int = 512) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > max_length:
        raise ValueError(f"Invalid {field}")
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise ValueError(f"Invalid {field}")
    return value.strip()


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
    recording_id = _required_text(recording.recording_id, "recording ID", max_length=128)
    owner_id = _required_text(recording.owner_account_id, "owner account ID", max_length=256)
    status = _required_text(recording.status, "recording status", max_length=32)
    media_path = _required_text(recording.media_path, "local recording path")
    account_id = _required_text(selected_account_id, "selected connected account", max_length=256)

    if recording.authorized is not True:
        raise PermissionError("Explicit recording-owner authorization is required")
    if owner_id != account_id:
        raise PermissionError("Recording belongs to a different account")
    if status != "completed":
        raise ValueError("Only completed recordings can be clipped")

    path = Path(media_path).expanduser()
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
