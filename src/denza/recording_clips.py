"""Clip completed live-stream recordings supplied as authorized local files.

This is an ingestion boundary, not a live-stream recorder: it never connects to
platforms, captures streams, downloads URLs, or bypasses account permissions.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
import hashlib
from pathlib import Path
from typing import Iterable

from .clip_workflow import ClipDraftBatch, create_clip_drafts, render_approved_candidate
from .clipper import SemanticJudge
from .media_storage import PrivateMediaStore
from .transcription import Transcriber


@dataclass(frozen=True)
class RecordingMetadata:
    recording_id: str
    owner_account_id: str
    status: str
    media_path: str
    authorized: bool


@dataclass(frozen=True)
class StoredRecordingReference:
    """Account-scoped pointer; persist this small record in the app's account database."""
    recording_id: str
    owner_account_id: str
    media_id: str
    sha256: str
    status: str = "completed"
    authorized: bool = True


def _recording_sha256(path: Path) -> str:
    """Hash a recording incrementally so large files are not loaded into memory."""
    digest = hashlib.sha256()
    with path.open("rb") as media_file:
        for chunk in iter(lambda: media_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _validated_recording_path(
    recording: RecordingMetadata, selected_account_id: str
) -> Path:
    if not isinstance(recording, RecordingMetadata):
        raise ValueError("Recording metadata is required")
    _required_text(recording.recording_id, "recording ID", max_length=128)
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
    return path


def _required_text(value: object, field: str, *, max_length: int = 512) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > max_length:
        raise ValueError(f"Invalid {field}")
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise ValueError(f"Invalid {field}")
    return value.strip()


def persist_completed_recording(
    recording: RecordingMetadata,
    *,
    selected_account_id: str,
    media_store: PrivateMediaStore,
    content_type: str = "video/mp4",
) -> StoredRecordingReference:
    """Copy an authorized completed recording into the private vault, streaming in chunks."""
    source = _validated_recording_path(recording, selected_account_id)
    stored = media_store.put_file(
        selected_account_id, source, filename=source.name, content_type=content_type
    )
    return StoredRecordingReference(
        recording_id=recording.recording_id,
        owner_account_id=recording.owner_account_id,
        media_id=stored["id"],
        sha256=stored["sha256"],
    )


def restore_stored_recording(
    reference: StoredRecordingReference,
    *,
    selected_account_id: str,
    media_store: PrivateMediaStore,
    destination: str | Path,
) -> RecordingMetadata:
    """Restore a vault recording to a private working path after account and digest checks."""
    if not isinstance(reference, StoredRecordingReference):
        raise ValueError("Stored recording reference is required")
    _required_text(reference.recording_id, "recording ID", max_length=128)
    owner = _required_text(reference.owner_account_id, "owner account ID", max_length=256)
    if reference.authorized is not True:
        raise PermissionError("Stored recording authorization is required")
    if reference.status != "completed":
        raise ValueError("Only completed stored recordings can be restored")
    if owner != _required_text(selected_account_id, "selected connected account", max_length=256):
        raise PermissionError("Stored recording belongs to a different account")
    result = media_store.materialize_to_path(
        selected_account_id, reference.media_id, destination
    )
    if result["sha256"] != reference.sha256:
        Path(destination).unlink(missing_ok=True)
        raise IOError("Stored recording reference digest does not match vault content")
    return RecordingMetadata(
        recording_id=reference.recording_id,
        owner_account_id=owner,
        status="completed",
        media_path=str(Path(destination).expanduser()),
        authorized=True,
    )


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
    path = _validated_recording_path(recording, selected_account_id)
    batch = create_clip_drafts(
        path, authorized=True, transcriber=transcriber, provider_name=provider_name,
        language=language, media_duration=media_duration, target_terms=target_terms,
        semantic_judge=semantic_judge, min_duration=min_duration,
        max_duration=max_duration, limit=limit,
    )
    return replace(batch, source_sha256=_recording_sha256(path))


def render_recording_clip_draft(
    recording: RecordingMetadata,
    batch: ClipDraftBatch,
    candidate_index: int,
    output_path: str | Path,
    *,
    selected_account_id: str,
    approved: bool,
    width: int = 1080,
    height: int = 1920,
) -> dict:
    """Render one candidate from its originating recording after explicit approval."""
    path = _validated_recording_path(recording, selected_account_id)
    if approved is not True:
        raise PermissionError("Clip must be explicitly approved before rendering")
    if not isinstance(batch, ClipDraftBatch) or batch.status != "approval_required":
        raise ValueError("An approval-required recording clip batch is required")
    if batch.source_name != path.name:
        raise ValueError("Clip draft batch does not belong to the selected recording file")
    if not batch.source_sha256 or batch.source_sha256 != _recording_sha256(path):
        raise ValueError("Recording content does not match the clip draft batch source")
    return render_approved_candidate(
        path, batch, candidate_index, output_path, approved=True,
        width=width, height=height,
    )
